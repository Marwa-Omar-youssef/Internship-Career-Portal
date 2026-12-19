from src.core.db_singleton import Database


class Repository:
    """Shared helper for repositories."""

    @staticmethod
    def transaction():
        """Unit of work: one cursor for several writes, committed or rolled back once.

        A model opens it when a business rule must be checked between reads and
        writes (for example, a status transition), then passes the cursor to the
        repository methods that do those reads and writes.
        """
        return Database.transaction()
