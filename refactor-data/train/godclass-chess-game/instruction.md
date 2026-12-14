# God Class Split in Chess Game

The repository in the current directory (`/app` in the task container) needs
refactoring. It is a git repository: the untouched code is the commit tagged
`baseline`.

chess_game.py contains ChessGame, one class that owns the board (list-of-lists grid, FEN
export, material count), move validation for every piece type, move parsing and
algebraic notation (including promotion), and the move history (undo, PGN movetext,
captured pieces). _is_legal() handles all six piece types in one if-chain with
cyclomatic complexity 30, and move() (complexity 25) parses, validates, promotes, builds
notation, mutates the board and records history inline. Board scans in legal_moves(),
fen() and material() are nested row × column loops, pgn() and fen() concatenate strings
in loops, and captured() sorts inside its loop. The module also has dead code: three
unused imports, an unreferenced helper, an unused local in move() and an unreachable
statement after a return in undo(). Split the responsibilities into focused
collaborators (new modules are allowed: e.g. a board, per-piece movement rules in a
dispatch table, notation/parsing helpers, and a move history), keep ChessGame in
chess_game.py as a thin facade with the same methods, `turn` attribute, return values
and exceptions, iterate squares without nested loops, sort once outside loops, build
text with join(), and remove the dead code. Done means: no function above cyclomatic
complexity 10, no quadratic loop patterns, no dead code, and the read-only tests still
pass.

## What is graded

Your final repository state is compared with the original. The score improves with:

- per-function cyclomatic complexity (radon, above 10 is penalised) and quadratic patterns such as nested loops or linear searches inside loops (weight 0.60)
- dead code: unused imports, functions, variables, unreachable blocks (weight 0.25)
- the test suite: every test that passes now must still pass (weight 0.15)

Leaving the code unchanged scores 0 and the reference refactor scores 1.
Behaviour must be preserved: if any file stops compiling, the test suite cannot
run, fewer tests pass than before, or a protected file is changed, the score is
-1, far below leaving the code unchanged.

## Rules

- The test suite is read-only — fix the source, not the tests.
- chess_game.py must keep the ChessGame facade.
- Do not edit anything under `tests/`.

## Checking your work

Run `refactor-check` at any time. It reports whether every file compiles, how many
tests pass compared with the untouched code, and the lint violations (it does not
show the score). `git diff baseline` shows everything you changed and
`git checkout baseline -- <file>` restores a file.

Budget: 30 tool calls.
