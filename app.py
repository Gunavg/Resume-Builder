from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from io import BytesIO
import pdfplumber
from pdfplumber.utils.exceptions import PdfminerException
from xhtml2pdf import pisa

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─── MODELS ────────────────────────────────────────────────
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)

class Resume(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(100), default='New Resume')
    personal_info = db.Column(db.Text, default='')
    education = db.Column(db.Text, default='')
    experience = db.Column(db.Text, default='')
    skills = db.Column(db.Text, default='')

# ─── HELPER FUNCTIONS ──────────────────────────────────────
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'pdf'

def extract_resume_text(pdf_file):
    try:
        if not hasattr(pdf_file, 'filename') or not allowed_file(pdf_file.filename):
            raise ValueError("Please upload a valid PDF file")

        text = ""
        with pdfplumber.open(pdf_file) as pdf:
            if len(pdf.pages) == 0:
                raise ValueError("PDF has no pages")

            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

        if not text.strip():
            raise ValueError("No readable text found (possibly scanned/image-only PDF)")

        return text

    except PdfminerException as e:
        if "No /Root object" in str(e):
            raise ValueError(
                "Invalid PDF: The file is not a valid PDF (missing root object). "
                "Please upload a real PDF created from Word, Google Docs, Canva, etc."
            )
        raise

    except Exception as e:
        raise ValueError(f"Error processing PDF: {str(e)}")

def parse_resume_sections(text):
    sections = {
        "personal_info": "",
        "education": "",
        "experience": "",
        "skills": "",
        "projects": "",
        "summary": ""
    }

    lines = [line.strip() for line in text.split('\n') if line.strip()]

    current_section = "personal_info"

    section_keywords = {
        "education": ["education", "degree", "b.e", "b.tech", "university", "cgpa"],
        "experience": ["experience", "intern", "worked", "company", "role"],
        "skills": ["skills", "technologies", "proficient", "tools"],
        "projects": ["project", "built", "developed", "github"],
        "summary": ["summary", "profile", "about", "objective"]
    }

    for line in lines:
        lower = line.lower()
        for sec, keywords in section_keywords.items():
            if any(kw in lower for kw in keywords):
                current_section = sec
                break
        sections[current_section] += line + "\n"

    for k in sections:
        sections[k] = sections[k].strip()

    return sections

# ─── ROUTES ────────────────────────────────────────────────
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            session['user_id'] = user.id
            session['username'] = user.username
            return redirect(url_for('dashboard'))
        flash('Invalid credentials!', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        if User.query.filter_by(username=username).first():
            flash('Username already exists!', 'danger')
        else:
            user = User(username=username, email=email, password=password)
            db.session.add(user)
            db.session.commit()
            flash('Registered successfully! Please login.', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    resumes = Resume.query.filter_by(user_id=session['user_id']).all()
    return render_template('dashboard.html', resumes=resumes, username=session.get('username', 'User'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/resume/new', methods=['GET', 'POST'])
def new_resume():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        resume = Resume(
            user_id=session['user_id'],
            title=request.form.get('title', 'New Resume'),
            personal_info=request.form.get('personal_info', ''),
            education=request.form.get('education', ''),
            experience=request.form.get('experience', ''),
            skills=request.form.get('skills', '')
        )
        db.session.add(resume)
        db.session.commit()
        flash('Resume created successfully!', 'success')
        return redirect(url_for('resume_view', resume_id=resume.id))
    return render_template('resume.html')

@app.route('/resume/<int:resume_id>')
def resume_view(resume_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    resume = Resume.query.filter_by(id=resume_id, user_id=session['user_id']).first()
    if resume is None:
        flash("Resume not found or you don't have permission.", 'danger')
        return redirect(url_for('dashboard'))
    return render_template('resume_view.html', resume=resume)

@app.route('/resume/download/pdf/<int:resume_id>')
def resume_download_pdf(resume_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    resume = Resume.query.filter_by(id=resume_id, user_id=session['user_id']).first()
    if resume is None:
        flash("Resume not found.", 'danger')
        return redirect(url_for('dashboard'))

    html_content = render_template('resume_print_pdf.html', resume=resume)

    buffer = BytesIO()
    pisa.CreatePDF(BytesIO(html_content.encode('utf-8')), dest=buffer)
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"{resume.title or 'Resume'}.pdf"
    )

@app.route('/delete/<int:resume_id>')
def delete_resume(resume_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    resume = Resume.query.filter_by(id=resume_id, user_id=session['user_id']).first()
    if resume:
        db.session.delete(resume)
        db.session.commit()
        flash('Resume deleted successfully.', 'success')
    else:
        flash('Resume not found.', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/templates')
def templates():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    templates_list = [
        {'id': 1, 'name': 'Modern Tech'},
        {'id': 2, 'name': 'Classic Pro'},
        {'id': 3, 'name': 'Creative'},
        {'id': 4, 'name': 'Corporate'}
    ]
    return render_template('templates.html', templates=templates_list)

@app.route('/template/<int:template_id>/edit', methods=['GET', 'POST'])
def template_editor(template_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    template_data = {
        1: {'name': 'Modern Tech'},
        2: {'name': 'Classic Pro'},
        3: {'name': 'Creative'},
        4: {'name': 'Corporate'}
    }.get(template_id, {'name': 'Default Template'})

    # Pre-fill from session if coming from upload
    parsed = session.get('parsed_resume', {})

    if request.method == 'POST':
        resume = Resume(
            user_id=session['user_id'],
            title=f"{template_data['name']} - {request.form.get('personal_info', '').splitlines()[0] or 'Resume'}",
            personal_info=request.form.get('personal_info', parsed.get('personal_info', '')),
            education=request.form.get('education', parsed.get('education', '')),
            experience=request.form.get('experience', parsed.get('experience', '')),
            skills=request.form.get('skills', parsed.get('skills', ''))
        )
        db.session.add(resume)
        db.session.commit()
        # Clear parsed data after save
        session.pop('parsed_resume', None)
        flash('Resume saved successfully!', 'success')
        return redirect(url_for('resume_view', resume_id=resume.id))

    return render_template('template_editor.html', template=template_data, parsed_resume=parsed)

@app.route('/ai-templates', methods=['GET', 'POST'])
def ai_templates():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        role = request.form.get('role', 'Unknown Role')
        level = request.form.get('level', 'Unknown Level')
        skills = request.form.get('skills', '')

        personal_info = f"{session.get('username', 'User')}\nEmail: user@example.com\nRole: {role}\nLevel: {level}"
        experience = f"Experience as {role}\n• Worked with {skills}\n• Strong problem-solving skills"
        education = "Bachelor of Engineering in Computer Science"

        resume = Resume(
            user_id=session['user_id'],
            title=f"AI Generated - {role}",
            personal_info=personal_info,
            education=education,
            experience=experience,
            skills=skills
        )
        db.session.add(resume)
        db.session.commit()
        flash('AI resume generated successfully!', 'success')
        return redirect(url_for('resume_view', resume_id=resume.id))

    return render_template('ai_templates.html')

@app.route('/upload', methods=['GET', 'POST'])
def upload_resume():
    if request.method == 'POST':
        if 'resume' not in request.files:
            flash('No file part in the request', 'danger')
            return redirect(request.url)

        file = request.files['resume']
        if file.filename == '':
            flash('No file selected', 'danger')
            return redirect(request.url)

        if file and allowed_file(file.filename):
            try:
                raw_text = extract_resume_text(file)
                parsed = parse_resume_sections(raw_text)
                session['parsed_resume'] = parsed
                session['original_filename'] = file.filename
                flash('Resume uploaded and parsed successfully!', 'success')
                return redirect(url_for('template_editor', template_id=1))

            except ValueError as ve:
                flash(str(ve), 'danger')
                return redirect(request.url)
            except Exception as e:
                flash(f"Unexpected error: {str(e)}", 'danger')
                return redirect(request.url)

        flash('Only PDF files are allowed', 'danger')
        return redirect(request.url)

    return render_template('upload.html')

# ─── INITIALIZE DB ─────────────────────────────────────────
with app.app_context():
    db.create_all()  # Use create_all() instead of drop+create in production
    print("✅ Database initialized successfully!")

if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)