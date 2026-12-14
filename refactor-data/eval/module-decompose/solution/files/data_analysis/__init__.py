"""Focused building blocks behind the public ``analysis_module`` API.

Each submodule owns one concern:

* ``preprocessing``   – per-record preprocessing, validation and normalisation
* ``correlation``     – pairwise correlation statistics and the correlation matrix
* ``patterns``        – ordered-triple trend pattern scoring
* ``outliers``        – median-distance outlier detection
* ``transforms``      – value-tier based record transformation
* ``reporting``       – human-readable text reports
"""
