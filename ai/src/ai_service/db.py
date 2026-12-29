from psycopg_pool import ConnectionPool


def open_pool(database_url: str) -> ConnectionPool:
    return ConnectionPool(database_url, min_size=1, max_size=4, open=True)
