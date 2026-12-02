# GarmentOS

**One app. Every sector. Full control.**

A garment factory management system built with Django and MySQL for **Heaven Fashion Limited**. An Authority user sits at the top and controls the whole system.

**Course:** CSE370 Database Systems, BRAC University
**Section:** 06 | **Group:** 01

## Team
- Yeasin Arafat Rabby
- Sazid Hossain
- Adika Tabassum


## Features
- Authority login with session-based access
- Staff and employee management (add, view, update, delete)
- Finance requests with approval by all authorities
- Attendance tracking
- Production tracking

Some of these are still being built.

## Technology
- Python 3.9
- Django 4.2
- MySQL
- HTML, CSS, JavaScript

## Documentation
Project proposal and diagrams are in the [`docs`](docs) folder:
- [Project proposal](docs/CSE370_S06_G1_GarmentOS.docx)
- [EER diagram](docs/EER.png)
- [Relational schema](docs/Schema.png)

## How to Run
1. Clone the repository:
   ```
   git clone https://github.com/YeasinRabby2001/CSE370-Database-System-Project.git
   cd CSE370-Database-System-Project
   ```
2. Create and activate a virtual environment:
   ```
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install the requirements:
   ```
   pip install -r requirements.txt
   ```
4. Create a MySQL database named `hfl`, then update the `DATABASES` section in `config/settings.py` with your MySQL username and password.
5. Create the tables and start the server:
   ```
   python manage.py migrate
   python manage.py