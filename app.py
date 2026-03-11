import os
from flask import Flask, render_template, request, redirect, session
from database import db
from models import *

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///placement.db"
app.config["SECRET_KEY"] = "aklnsdnlnsdlvndslvnjdnvsldvnlnvlcjvncvckm"
app.config["UPLOAD_FOLDER"] = "static/uploads"

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db.init_app(app)

with app.app_context():
    db.create_all()

@app.route("/", methods=["GET","POST"])
def home():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        if email == "admin@gmail.com" and password == "admin":
            session["role"] = "admin"
            return redirect("/admin")

        student = Student.query.filter_by(email=email, password=password).first()
        if student:
            if getattr(student, "status", "Active") == "Blacklisted":
                return render_template("login.html", error="Your account has been blacklisted by Admin.")
            session["user_id"] = student.id
            session["role"] = "student"
            return redirect("/student_dashboard")

        company = Company.query.filter((Company.hr_contact == email) | (Company.website == email) | (Company.company_name == email)).filter_by(password=password).first()
        if company:
            if company.approval_status == "Blacklisted":
                return render_template("login.html", error="Your account has been blacklisted by Admin.")
            if company.approval_status == "Pending":
                return render_template("login.html", error="Your account is pending admin approval.")
            session["user_id"] = company.id
            session["role"] = "company"
            return redirect("/company_dashboard")

        return render_template("login.html", error="Invalid Credentials")
    return render_template("login.html")

@app.route("/register_student", methods=["GET","POST"])
def register_student():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        resume_filename = None
        if "resume" in request.files:
            file = request.files["resume"]
            if file.filename != "":
                resume_filename = file.filename
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], resume_filename))

        student = Student(name=name,email=email,password=password,resume=resume_filename)
        db.session.add(student)
        db.session.commit()
        return redirect("/")
    return render_template("register_student.html")

@app.route("/register_company", methods=["GET","POST"])
def register_company():
    if request.method == "POST":
        company = Company(
            company_name=request.form["name"],
            industry=request.form.get("industry", ""),
            hr_contact=request.form["hr"],
            website=request.form["website"],
            password=request.form["password"]
        )
        db.session.add(company)
        db.session.commit()
        return redirect("/")
    return render_template("register_company.html")

@app.route("/admin")
def admin_dashboard():
    if session.get("role") != "admin": return redirect("/")
    
    student_query = request.args.get("student_query", "")
    company_query = request.args.get("company_query", "")
    
    students = Student.query.all()
    if student_query:
        # Search by name or email (as contact) or ID
        students = [s for s in students if student_query.lower() in s.name.lower() or student_query.lower() in s.email.lower() or str(s.id) == student_query]
        
    companies = Company.query.all()
    if company_query:
        # Search by name or industry
        companies = [c for c in companies if company_query.lower() in c.company_name.lower() or (c.industry and company_query.lower() in c.industry.lower())]
        
    drives = PlacementDrive.query.all()
    applications = Application.query.all()
    return render_template("admin_dashboard.html",students=students,companies=companies,drives=drives,applications=applications, student_query=student_query, company_query=company_query)

@app.route("/approve_company/<int:id>")
def approve_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = Company.query.get(id)
    if company:
        company.approval_status = "Approved"
        db.session.commit()
    return redirect("/admin")

@app.route("/reject_company/<int:id>")
def reject_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = Company.query.get(id)
    if company:
        company.approval_status = "Rejected"
        db.session.commit()
    return redirect("/admin")

@app.route("/blacklist_company/<int:id>")
def blacklist_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = Company.query.get(id)
    if company:
        company.approval_status = "Blacklisted"
        db.session.commit()
    return redirect("/admin")

@app.route("/blacklist_student/<int:id>")
def blacklist_student(id):
    if session.get("role") != "admin": return redirect("/")
    student = Student.query.get(id)
    if student:
        student.status = "Blacklisted"
        db.session.commit()
    return redirect("/admin")

@app.route("/unblacklist_student/<int:id>")
def unblacklist_student(id):
    if session.get("role") != "admin": return redirect("/")
    student = Student.query.get(id)
    if student:
        student.status = "Active"
        db.session.commit()
    return redirect("/admin")

@app.route("/unblacklist_company/<int:id>")
def unblacklist_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = Company.query.get(id)
    if company:
        company.approval_status = "Approved"
        db.session.commit()
    return redirect("/admin")

@app.route("/approve_drive/<int:id>")
def approve_drive(id):
    if session.get("role") != "admin": return redirect("/")
    drive = PlacementDrive.query.get(id)
    if drive:
        drive.status = "Approved"
        db.session.commit()
    return redirect("/admin")

@app.route("/reject_drive/<int:id>")
def reject_drive(id):
    if session.get("role") != "admin": return redirect("/")
    drive = PlacementDrive.query.get(id)
    if drive:
        drive.status = "Rejected"
        db.session.commit()
    return redirect("/admin")

@app.route("/complete_drive/<int:id>")
def complete_drive(id):
    if session.get("role") not in ["admin","company"]: return redirect("/")
    drive = PlacementDrive.query.get(id)
    if drive:
        if session.get("role") == "company" and drive.company_id != session.get("user_id"):
            return redirect("/company_dashboard")
        drive.status = "Completed"
        db.session.commit()
    return redirect("/admin" if session.get("role") == "admin" else "/company_dashboard")

@app.route("/create_drive", methods=["GET","POST"])
def create_drive():
    if session.get("role") != "company": return redirect("/")
    if request.method == "POST":
        drive = PlacementDrive(
            company_id=session.get("user_id"),
            job_title=request.form["title"],
            description=request.form["description"],
            eligibility=request.form["eligibility"],
            skills_required=request.form.get("skills", ""),
            experience=request.form.get("experience", ""),
            salary_range=request.form.get("salary", ""),
            deadline=request.form["deadline"]
        )
        db.session.add(drive)
        db.session.commit()
        return redirect("/company_dashboard")
    return render_template("create_drive.html")

@app.route("/company_dashboard")
def company_dashboard():
    if session.get("role") != "company": return redirect("/")
    company = Company.query.get(session.get("user_id"))
    upcoming_drives = PlacementDrive.query.filter_by(company_id=company.id).filter(PlacementDrive.status != "Completed").all()
    closed_drives = PlacementDrive.query.filter_by(company_id=company.id,status="Completed").all()
    return render_template("company_dashboard.html",company=company,upcoming_drives=upcoming_drives,closed_drives=closed_drives)

@app.route("/drive_applications/<int:id>")
def drive_applications(id):
    if session.get("role") != "company": return redirect("/")
    drive = PlacementDrive.query.get(id)
    if not drive or drive.company_id != session.get("user_id"):
        return redirect("/company_dashboard")
    applications = Application.query.filter_by(drive_id=id).all()
    return render_template("drive_applications.html",drive=drive,applications=applications)

@app.route("/update_application/<int:app_id>/<string:status>")
def update_application(app_id,status):
    if session.get("role") != "company": return redirect("/")
    application = Application.query.get(app_id)
    if application and application.drive.company_id == session.get("user_id"):
        application.status = status
        db.session.commit()
    return redirect(f"/drive_applications/{application.drive_id}" if application else "/company_dashboard")

@app.route("/student_dashboard")
def student_dashboard():
    if session.get("role")!= "student": return redirect("/")
    student = Student.query.get(session.get("user_id"))
    job_query = request.args.get("job_query", "")
    
    approved_companies = Company.query.filter_by(approval_status="Approved").all()
    approved_drives_query = PlacementDrive.query.filter_by(status="Approved")
    
    if job_query:
        approved_drives_list = approved_drives_query.all()
        approved_drives = [d for d in approved_drives_list if job_query.lower() in d.job_title.lower() or (d.skills_required and job_query.lower() in d.skills_required.lower()) or (d.company and job_query.lower() in d.company.company_name.lower())]
    else:
        approved_drives = approved_drives_query.all()
        
    applications = Application.query.filter_by(student_id=student.id).all()
    return render_template("student_dashboard.html",student=student,companies=approved_companies,drives=approved_drives,applications=applications, job_query=job_query)

@app.route("/update_profile", methods=["GET", "POST"])
def update_profile():
    if session.get("role") != "student": return redirect("/")
    student = Student.query.get(session.get("user_id"))
    if request.method == "POST":
        student.education = request.form.get("education", student.education)
        student.skills = request.form.get("skills", student.skills)
        if "resume" in request.files:
            file = request.files["resume"]
            if file.filename != "":
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], file.filename))
                student.resume = file.filename
        db.session.commit()
        return redirect("/student_dashboard")
    return render_template("update_profile.html", student=student)

@app.route("/drive_details/<int:id>")
def drive_details(id):
    if session.get("role") != "student": return redirect("/")
    drive = PlacementDrive.query.get(id)
    if not drive or drive.status != "Approved":
        return redirect("/student_dashboard")
    has_applied = Application.query.filter_by(student_id=session.get("user_id"),drive_id=id).first() is not None
    return render_template("drive_details.html",drive=drive,has_applied=has_applied)

@app.route("/apply/<int:drive_id>")
def apply(drive_id):
    if session.get("role") != "student": return redirect("/")
    student_id = session.get("user_id")
    existing = Application.query.filter_by(student_id=student_id,drive_id=drive_id).first()
    if existing:
        return redirect(f"/drive_details/{drive_id}")
    application = Application(student_id=student_id,drive_id=drive_id)
    db.session.add(application)
    db.session.commit()
    return redirect("/student_dashboard")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)