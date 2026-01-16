# WorkSure - Escrow Platform MVP

WorkSure is a complete MVP escrow web application for freelancers and clients. It provides a secure platform where clients can post jobs, fund them in escrow, and release payments only when work is completed and approved.

## Features

### User Roles

- **Client**: Post jobs, fund projects, approve/reject work submissions
- **Freelancer**: Browse jobs, accept jobs, submit completed work
- **Admin**: Approve users, view all jobs and transactions, resolve disputes

### Core Features

- User registration with role selection (Client/Freelancer)
- Job posting and job listing
- Escrow simulation:
  - Client funds project → status = "In Escrow"
  - Freelancer submits work → status = "Pending Approval"
  - Client approves → status = "Released"
- Simple dispute flagging system
- Admin dashboard for user and transaction management

## Tech Stack

- **Backend**: Django (latest stable)
- **Database**: SQLite (default Django DB)
- **Frontend**: Bootstrap 5 + HTML + minimal JavaScript
- **Authentication**: Django auth system

## Installation

1. **Clone or navigate to the project directory**

2. **Create a virtual environment (recommended)**
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**
   - Windows:
     ```bash
     venv\Scripts\activate
     ```
   - Linux/Mac:
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run migrations**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Create a superuser (admin account)**
   ```bash
   python manage.py createsuperuser
   ```

7. **Run the development server**
   ```bash
   python manage.py runserver
   ```

8. **Access the application**
   - Main site: http://127.0.0.1:8000/
   - Admin panel: http://127.0.0.1:8000/admin/

## Project Structure

```
worksure/
├── manage.py
├── requirements.txt
├── README.md
├── worksure/          # Main project settings
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── core/              # Main application
│   ├── __init__.py
│   ├── admin.py      # Admin customizations
│   ├── apps.py
│   ├── models.py     # Data models
│   ├── views.py      # View logic
│   ├── forms.py      # Form definitions
│   └── urls.py       # URL routing
└── templates/         # HTML templates
    ├── base.html
    └── core/
        ├── home.html
        ├── login.html
        ├── register.html
        ├── client_dashboard.html
        ├── freelancer_dashboard.html
        └── ... (other templates)
```

## Usage Guide

### For Clients

1. **Register** as a Client
2. **Wait for admin approval** (if required)
3. **Create a job** from the dashboard
4. **Fund the job** to put it in escrow
5. **Review and approve** work submissions
6. **Release escrow** when satisfied

### For Freelancers

1. **Register** as a Freelancer
2. **Wait for admin approval** (if required)
3. **Browse available jobs**
4. **Accept a job** you're interested in
5. **Submit completed work** for client review
6. **Receive payment** after approval

### For Admins

1. **Login** to the admin panel
2. **Approve users** from the User section
3. **View all jobs** and transactions
4. **Resolve disputes** when raised

## Models

- **Profile**: Extends Django User with role (Client/Freelancer)
- **Job**: Job postings created by clients
- **EscrowTransaction**: Tracks escrow funding and release
- **Submission**: Work submissions by freelancers
- **Dispute**: Dispute tracking and resolution

## Important Notes

- **Payment Simulation**: This is an MVP with simulated payments. No real payment processing is implemented.
- **Admin Approval**: Users must be approved by an admin before they can fully use the platform (configurable in admin panel).
- **File Uploads**: Submission files are stored in the `media/submissions/` directory.

## Development

This project was built as a final-year university project that could later be scaled into a real startup. It follows Django best practices:

- Class-based views where appropriate
- Clean folder structure
- Comprehensive comments
- Bootstrap 5 for modern UI
- No external APIs (simulated payments)

## License

This project is built for educational purposes.

## Support

For issues or questions, please refer to the Django documentation or contact the development team.

---

**Built with ❤️ for secure freelancing**

