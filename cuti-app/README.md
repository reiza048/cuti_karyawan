# CutiApp - Full package (MySQL + phpMyAdmin + Flask + Bootstrap UI)

## What is included
- Docker Compose (app + MySQL + phpMyAdmin)
- Backend: Flask REST API with JWT auth
- UI: Bootstrap static pages (login/register/dashboard/admin/manager)
- SQL schema (sql/schema.sql) to import into MySQL if desired
- Logs and attendance features

## Quick start (Docker)
1. Extract this package
2. Run:
   docker-compose up --build
3. Visit:
   - App: http://localhost:5000/
   - phpMyAdmin: http://localhost:8080/ (login root / root)

## Default seeded accounts (if DB is empty)
- admin / admin123
- manager / manager123
- user / user123

## To import SQL manually
- Use phpMyAdmin (http://localhost:8080/) and import `sql/schema.sql`
- Or run: `mysql -u root -p < sql/schema.sql` (after creating DB)

## Notes
- Change JWT secret and DB passwords in docker-compose for production.
- The SQL file includes placeholder bcrypt hashes; if you import manually, it's easier to let the app seed initial users.
