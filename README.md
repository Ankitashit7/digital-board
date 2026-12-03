# Digital Notice Board Management System (DNBMS)

A web-based Digital Notice Board Management System built with **HTML5, CSS3, JavaScript, and Python Django**. SQLite is used by default for local development; MySQL is also supported.

## Implemented Features

- **User Authentication & Role Administration (D1)**: Student/employee registration, unified login, role-based access control (`Admin` vs `Student`), and admin user management.
- **Notice Creation & Content Management (D2)**: Publish/draft notices, edit/delete notices, PDF/image/document attachment uploads, view & download tracking, and automatic expiry hiding.
- **Display Scheduling & Device Management (D3)**: Register campus display board terminals, monitor online/offline/maintenance status and playback counts, and schedule timed notice slots.
- **Live Digital Display Board**: Full-screen public signage view (`/display/`) with live clock, priority ticker, auto-rotating slides, and 15-second background sync via `/api/display-notices/`.
- **Student Notice Viewing & Feedback (D4)**: Search by keyword, filter by department/category/priority, download attachments, and submit notice feedback.

## Project Structure

```
Digital_Notice_Board/
├── config/               # Django settings, URLs, WSGI, PyMySQL setup
├── noticeboard/          # Models (D1-D4), views, forms, URLs, tests, seed command
├── templates/            # Home, login, register, dashboards, notice forms, display board
├── static/               # CSS & JavaScript assets
└── media/notices/        # Uploaded PDF and image attachments
```

## Setup & Running Locally

1. Ensure MySQL is running and database `digital_notice_board` exists:
   ```sql
   CREATE DATABASE IF NOT EXISTS digital_notice_board CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
2. Activate the virtual environment and initialize the local SQLite database:
   ```bash
   cd Digital_Notice_Board
   python manage.py migrate
   python manage.py seed_demo_data
   ```
   On Windows PowerShell, use `npm.cmd` if the `npm` command is blocked by script execution policy:
   ```powershell
   npm.cmd run migrate
   npm.cmd run seed
   ```
3. Start the development server:
   ```bash
   python manage.py runserver
   ```
   Or on Windows PowerShell:
   ```powershell
   npm.cmd run dev
   ```
   MySQL can be selected by setting `USE_SQLITE=0` and configuring `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in the environment.
4. Open in browser:
   - Home: `http://127.0.0.1:8000/`
   - Live Display Board: `http://127.0.0.1:8000/display/`
   - Demo Admin: `admin` / `Admin@123`
   - Demo Student: `ankita` / `Student@123`
