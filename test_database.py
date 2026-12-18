"""Run the database smoke test on an isolated DATABASE_URL."""

if __name__ == "__main__":
    from tests.test_database import test_database_flow

    test_database_flow()
