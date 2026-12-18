from sqlalchemy import text

from app import models
from app.database import engine


def main() -> None:
    with engine.begin() as connection:
        models.Base.metadata.create_all(bind=connection)

        connection.execute(
            text(
                """
                CREATE OR REPLACE FUNCTION reject_order_history_mutation()
                RETURNS trigger
                LANGUAGE plpgsql
                AS $$
                BEGIN
                    RAISE EXCEPTION 'order_history is append-only';
                END;
                $$;
                """
            )
        )

        connection.execute(
            text(
                "DROP TRIGGER IF EXISTS order_history_append_only "
                "ON order_history"
            )
        )

        connection.execute(
            text(
                """
                CREATE TRIGGER order_history_append_only
                BEFORE UPDATE OR DELETE OR TRUNCATE ON order_history
                FOR EACH STATEMENT
                EXECUTE FUNCTION reject_order_history_mutation()
                """
            )
        )

    print("Database schema created successfully.")


if __name__ == "__main__":
    main()