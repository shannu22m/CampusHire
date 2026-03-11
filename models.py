from database import db

class Student(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    name=db.Column(db.String(100))
    email=db.Column(db.String(100),unique=True)
    password=db.Column(db.String(200))
    resume=db.Column(db.String(200))
    education=db.Column(db.String(200))
    skills=db.Column(db.String(300))
    status=db.Column(db.String(50), default='Active')

class Company(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    company_name=db.Column(db.String(100))
    industry=db.Column(db.String(100))
    hr_contact=db.Column(db.String(100))
    website=db.Column(db.String(200))
    password=db.Column(db.String(200))
    approval_status=db.Column(db.String(50),default="Pending")

class PlacementDrive(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    company_id=db.Column(db.Integer, db.ForeignKey('company.id'))
    job_title=db.Column(db.String(100))
    description=db.Column(db.String(300))
    eligibility=db.Column(db.String(200))
    skills_required=db.Column(db.String(200))
    experience=db.Column(db.String(100))
    salary_range=db.Column(db.String(100))
    deadline=db.Column(db.String(50))
    status=db.Column(db.String(50),default="Pending")
    
    company = db.relationship('Company', backref=db.backref('drives', lazy=True))

class Application(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    student_id=db.Column(db.Integer, db.ForeignKey('student.id'))
    drive_id=db.Column(db.Integer, db.ForeignKey('placement_drive.id'))
    status=db.Column(db.String(50),default="Applied")
    
    student = db.relationship('Student', backref=db.backref('applications', lazy=True))
    drive = db.relationship('PlacementDrive', backref=db.backref('applications', lazy=True))