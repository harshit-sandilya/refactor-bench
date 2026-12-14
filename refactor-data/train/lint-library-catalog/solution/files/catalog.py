"""A small in-memory library catalogue: books, copies, members and loans."""

import re
from datetime import date, timedelta

ISBN_PATTERN = re.compile(r"^97[89]\-?\d{10}$")
LOAN_DAYS = 21
DAILY_FINE_CENTS = 25
MAX_LOANS_PER_MEMBER = 3


class CatalogError(Exception):
    """Raised for any invalid catalogue operation."""


def clean_isbn(raw):
    """Strip spaces and hyphens; validate the 13-digit ISBN prefix."""
    if not isinstance(raw, str):
        raise CatalogError("isbn must be a string")
    compact = raw.replace(" ", "").replace("-", "")
    if not ISBN_PATTERN.match(compact):
        raise CatalogError(f"invalid isbn {raw!r}")
    return compact


def normalise_title(title):
    """Collapse whitespace and title-case a book title."""
    return " ".join(word.capitalize() for word in title.split())


class Library:
    """Holds titles, available copy counts and active loans."""

    def __init__(self):
        self.books = {}
        self.copies = {}
        self.loans = {}

    def add_book(self, isbn, title, author, copies=1):
        """Register a title (or add copies of an existing one)."""
        key = clean_isbn(isbn)
        if copies < 1:
            raise CatalogError("copies must be positive")
        if key not in self.books:
            self.books[key] = {
                "title": normalise_title(title),
                "author": author.strip(),
            }
            self.copies[key] = 0
        self.copies[key] += copies
        return key

    def available(self, isbn):
        """Number of copies currently on the shelf."""
        return self.copies.get(clean_isbn(isbn), 0)

    def member_loans(self, member):
        """ISBNs currently borrowed by *member*, oldest first."""
        ordered = sorted(self.loans.items(), key=lambda kv: kv[1])
        return [isbn for (who, isbn), _ in ordered if who == member]

    def checkout(self, isbn, member, today=None):
        """Lend one copy to *member*; return the due date."""
        if today is None:
            today = date.today()
        key = clean_isbn(isbn)
        if key not in self.books:
            raise CatalogError(f"unknown isbn {key}")
        if self.copies[key] == 0:
            raise CatalogError("no copies available")
        if (member, key) in self.loans:
            raise CatalogError("member already has this title")
        if len(self.member_loans(member)) >= MAX_LOANS_PER_MEMBER:
            raise CatalogError("loan limit reached")
        self.copies[key] -= 1
        self.loans[(member, key)] = today
        return today + timedelta(days=LOAN_DAYS)

    def checkin(self, isbn, member, today=None):
        """Return a copy; give back the fine owed in cents."""
        key = clean_isbn(isbn)
        if (member, key) not in self.loans:
            raise CatalogError("no such loan")
        borrowed = self.loans.pop((member, key))
        self.copies[key] += 1
        returned_on = today if today is not None else date.today()
        return overdue_fine(borrowed, returned_on)

    def search(self, text):
        """Titles or authors containing *text*, sorted by title."""
        needle = text.strip().lower()
        hits = []
        for isbn, record in self.books.items():
            title = record.get("title")
            if needle in title.lower() or needle in record["author"].lower():
                hits.append((title, isbn))
        return [isbn for _, isbn in sorted(hits)]


def overdue_fine(borrowed_on, returned_on):
    """Fine in cents for a loan returned on *returned_on*."""
    due = borrowed_on + timedelta(days=LOAN_DAYS)
    late_days = (returned_on - due).days
    if late_days <= 0:
        return 0
    return late_days * DAILY_FINE_CENTS


def reminder_lines(library, members):
    """One reminder line per member who currently has books out."""
    lines = []
    for name in members:
        titles = sorted(
            library.books[i]["title"] for i in library.member_loans(name)
        )
        if not titles:
            continue
        lines.append(f"Dear {name}, please return: {'; '.join(titles)}")
    return lines


def summary_lines(library):
    """Human-readable stock list, one line per title in ISBN order."""
    out = []
    for isbn in sorted(library.books):
        record = library.books[isbn]
        out.append(
            f"{isbn}  {record['title']} by {record['author']} "
            f"({library.copies[isbn]} on shelf)"
        )
    return out
