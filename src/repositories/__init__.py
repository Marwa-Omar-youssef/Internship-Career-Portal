"""Repository layer (Bonus 1C): the only code that reads or writes stored data.

Each repository owns the SQL for one table group (or the résumé files on disk).
Models call repositories and keep the business rules; controllers call models
and never touch SQL, connections or files directly.
"""
