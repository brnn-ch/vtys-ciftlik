-- Role for the web app. It may read and change rows and run the procedures,
-- but it cannot create, change or drop tables, views or triggers: that needs
-- ALTER or CONTROL, which the role does not get.
-- The login and user are made by: python -m scripts.create_app_user

IF DATABASE_PRINCIPAL_ID('rol_uygulama') IS NULL
    CREATE ROLE rol_uygulama;
GO

GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON SCHEMA::dbo TO rol_uygulama;
GO
