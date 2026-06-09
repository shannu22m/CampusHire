import os
import secrets
from flask import Flask, render_template, request, redirect, session, abort
from database import db
from models import Student, Company, PlacementDrive, Application
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)

# ── Config must be set before db.init_app / session usage ──────────────────
app.config["SECRET_KEY"] = "aklnsdnlnsdlvndslvnjdnvsldvnlnvlcjvncvckm"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///placement.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = "static/uploads"

ALLOWED_EXTENSIONS = {'pdf'}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db.init_app(app)

with app.app_context():
    db.create_all()

# ── CSRF helpers ─────────────────────────────────────────────────────────────
def generate_csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(16)
    return session['_csrf_token']

app.jinja_env.globals['csrf_token'] = generate_csrf_token

@app.before_request
def csrf_protect():
    if request.method == "POST":
        token = session.get('_csrf_token', None)
        form_token = request.form.get('_csrf_token')
        if not token or token != form_token:
            abort(403)

# ── Utility ──────────────────────────────────────────────────────────────────
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ── Routes ───────────────────────────────────────────────────────────────────
@app.route("/", methods=["GET","POST"])
def home():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        admin_email = "admin@gmail.com"
        admin_pass = "admin"

        if email == admin_email and password == admin_pass:
            session["role"] = "admin"
            return redirect("/admin")

        student = Student.query.filter_by(email=email).first()
        if student and (student.password == password or check_password_hash(student.password, password)):
            if getattr(student, "status", "Active") == "Blacklisted":
                return render_template("login.html", error="Your account has been blacklisted by Admin.")
            session["user_id"] = student.id
            session["role"] = "student"
            return redirect("/student_dashboard")

        company = Company.query.filter((Company.hr_contact == email) | (Company.website == email) | (Company.company_name == email)).first()
        if company and (company.password == password or check_password_hash(company.password, password)):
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
        password = generate_password_hash(request.form["password"])

        student = Student(name=name, email=email, password=password)
        db.session.add(student)

        if "resume" in request.files:
            file = request.files["resume"]
            if file and file.filename != "":
                if not allowed_file(file.filename):
                    return render_template("register_student.html", error="Only PDF files are allowed for resumes.")
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                student.resume = filename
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
            password=generate_password_hash(request.form["password"])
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
        students = [s for s in students if student_query.lower() in s.name.lower() or student_query.lower() in s.email.lower() or str(s.id) == student_query]
        
    companies = Company.query.all()
    if company_query:
        companies = [c for c in companies if company_query.lower() in c.company_name.lower() or (c.industry and company_query.lower() in c.industry.lower())]
        
    drives = PlacementDrive.query.all()
    applications = Application.query.all()

    pending_companies_count = Company.query.filter_by(approval_status="Pending").count()
    registered_companies_count = Company.query.filter(Company.approval_status != "Pending").count()
    students_count = Student.query.count()
    drives_count = PlacementDrive.query.count()
    applications_count = Application.query.count()

    return render_template(
        "admin_dashboard.html",
        students=students, companies=companies, drives=drives, applications=applications,
        student_query=student_query, company_query=company_query,
        pending_companies_count=pending_companies_count,
        registered_companies_count=registered_companies_count,
        students_count=students_count,
        drives_count=drives_count,
        applications_count=applications_count
    )

@app.route("/approve_company/<int:id>", methods=["POST"])
def approve_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = db.session.get(Company, id)
    if company:
        company.approval_status = "Approved"
        db.session.commit()
    return redirect("/admin")

@app.route("/reject_company/<int:id>", methods=["POST"])
def reject_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = db.session.get(Company, id)
    if company:
        company.approval_status = "Rejected"
        db.session.commit()
    return redirect("/admin")

@app.route("/blacklist_company/<int:id>", methods=["POST"])
def blacklist_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = db.session.get(Company, id)
    if company:
        company.approval_status = "Blacklisted"
        db.session.commit()
    return redirect("/admin")

@app.route("/blacklist_student/<int:id>", methods=["POST"])
def blacklist_student(id):
    if session.get("role") != "admin": return redirect("/")
    student = db.session.get(Student, id)
    if student:
        student.status = "Blacklisted"
        db.session.commit()
    return redirect("/admin")

@app.route("/unblacklist_student/<int:id>", methods=["POST"])
def unblacklist_student(id):
    if session.get("role") != "admin": return redirect("/")
    student = db.session.get(Student, id)
    if student:
        student.status = "Active"
        db.session.commit()
    return redirect("/admin")

@app.route("/unblacklist_company/<int:id>", methods=["POST"])
def unblacklist_company(id):
    if session.get("role") != "admin": return redirect("/")
    company = db.session.get(Company, id)
    if company:
        company.approval_status = "Approved"
        db.session.commit()
    return redirect("/admin")

@app.route("/approve_drive/<int:id>", methods=["POST"])
def approve_drive(id):
    if session.get("role") != "admin": return redirect("/")
    drive = db.session.get(PlacementDrive, id)
    if drive:
        drive.status = "Approved"
        db.session.commit()
    return redirect("/admin")

@app.route("/reject_drive/<int:id>", methods=["POST"])
def reject_drive(id):
    if session.get("role") != "admin": return redirect("/")
    drive = db.session.get(PlacementDrive, id)
    if drive:
        drive.status = "Rejected"
        db.session.commit()
    return redirect("/admin")

@app.route("/complete_drive/<int:id>", methods=["POST"])
def complete_drive(id):
    if session.get("role") not in ["admin","company"]: return redirect("/")
    drive = db.session.get(PlacementDrive, id)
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
    company = db.session.get(Company, session.get("user_id"))
    upcoming_drives = PlacementDrive.query.filter_by(company_id=company.id).filter(PlacementDrive.status != "Completed").all()
    closed_drives = PlacementDrive.query.filter_by(company_id=company.id,status="Completed").all()
    return render_template("company_dashboard.html",company=company,upcoming_drives=upcoming_drives,closed_drives=closed_drives)

@app.route("/drive_applications/<int:id>")
def drive_applications(id):
    if session.get("role") != "company": return redirect("/")
    drive = db.session.get(PlacementDrive, id)
    if not drive or drive.company_id != session.get("user_id"):
        return redirect("/company_dashboard")
    applications = Application.query.filter_by(drive_id=id).all()
    return render_template("drive_applications.html",drive=drive,applications=applications)

@app.route("/update_application/<int:app_id>/<string:status>", methods=["POST"])
def update_application(app_id,status):
    if session.get("role") != "company": return redirect("/")
    application = db.session.get(Application, app_id)
    if application and application.drive.company_id == session.get("user_id"):
        application.status = status
        db.session.commit()
    return redirect(f"/drive_applications/{application.drive_id}" if application else "/company_dashboard")

@app.route("/student_dashboard")
def student_dashboard():
    if session.get("role") != "student": return redirect("/")
    student = db.session.get(Student, session.get("user_id"))
    job_query = request.args.get("job_query", "")
    
    approved_drives_query = PlacementDrive.query.filter_by(status="Approved")
    
    if job_query:
        approved_drives_list = approved_drives_query.all()
        approved_drives = [d for d in approved_drives_list if job_query.lower() in d.job_title.lower() or (d.skills_required and job_query.lower() in d.skills_required.lower()) or (d.company and job_query.lower() in d.company.company_name.lower())]
    else:
        approved_drives = approved_drives_query.all()
        
    applications = Application.query.filter_by(student_id=student.id).all()
    return render_template("student_dashboard.html",student=student,drives=approved_drives,applications=applications, job_query=job_query)

@app.route("/update_profile", methods=["GET", "POST"])
def update_profile():
    if session.get("role") != "student": return redirect("/")
    student = db.session.get(Student, session.get("user_id"))
    if request.method == "POST":
        student.education = request.form.get("education", student.education)
        student.skills = request.form.get("skills", student.skills)
        if "resume" in request.files:
            file = request.files["resume"]
            if file and file.filename != "":
                if not allowed_file(file.filename):
                    return render_template("update_profile.html", student=student, error="Only PDF files are allowed for resumes.")
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                student.resume = filename
        db.session.commit()
        return redirect("/student_dashboard")
    return render_template("update_profile.html", student=student)

@app.route("/drive_details/<int:id>")
def drive_details(id):
    if session.get("role") != "student": return redirect("/")
    drive = db.session.get(PlacementDrive, id)
    if not drive or drive.status != "Approved":
        return redirect("/student_dashboard")
    has_applied = Application.query.filter_by(student_id=session.get("user_id"),drive_id=id).first() is not None
    return render_template("drive_details.html",drive=drive,has_applied=has_applied)

@app.route("/apply/<int:drive_id>", methods=["POST"])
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