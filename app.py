import streamlit as st
import random
import datetime
import io
import sqlite3
import hashlib
import secrets
import hmac
import time

# Optional packages
try:
    from google import genai
except Exception:
    genai = None

try:
    from pypdf import PdfReader
except Exception:
    try:
        from PyPDF2 import PdfReader
    except Exception:
        PdfReader = None

st.set_page_config(page_title="PrepNova", page_icon="🚀", layout="wide")

# -------------------- SESSION STATE --------------------
DEFAULTS = {
    "page": "Home",
    "logged_in": False,
    "selected_feature": "",
    "mock_question": "",
    "mock_history": [],
    "gd_topic": "",
    "gd_response": "",
    "chat_history": [],
    "vocab_seen": [],
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# -------------------- AI HELPER --------------------

def get_ai_client():
    if genai is None:
        return None

    try:
        api_key = st.secrets.get("GEMINI_API_KEY", "")

        if not api_key:
            return None

        return genai.Client(api_key=api_key)

    except Exception:
        return None


client = get_ai_client()


def ask_ai(prompt):

    if client is None:
        return (
            "⚠️ AI service is not configured. "
            "Please check the Gemini API package and API key."
        )

    try:
        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=prompt
        )

        return response.text or "⚠️ AI returned an empty response. Please try again."

    except Exception as e:

        error = str(e)

        if "429" in error or "RESOURCE_EXHAUSTED" in error:
            return (
                "⚠️ Daily AI Usage Limit Reached!\n\n"
                "You have reached today's AI request limit. "
                "Please try again after the daily quota resets.\n\n"
                "Thank you for using PrepNova! 💙"
            )

        elif "503" in error or "UNAVAILABLE" in error:
            return (
                "⚠️ Our AI assistant is temporarily busy. "
                "Please try again in a few moments."
            )

        else:
            return (
                "⚠️ AI service is temporarily unavailable. "
                "Please try again later."
            )

# -------------------- DESIGN --------------------
st.markdown("""
<style>
.stApp {background:#F5F7FC;}
.block-container {padding-top:1.5rem; padding-bottom:2rem;}
.hero {background:linear-gradient(120deg,#10264A,#2456A4);padding:42px 28px;border-radius:20px;color:white;text-align:center;}
.hero h1,.hero p {color:white;}


.card {
    background: linear-gradient(145deg, #FFFFFF, #F5F9FF);
    border: 1px solid #DCE8F7;
    border-radius: 20px;
    padding: 22px;
    height: 195px;
    box-sizing: border-box;
    box-shadow: 0 5px 18px rgba(24, 65, 120, 0.07);
    display: flex;
    flex-direction: column;
    text-align: center;
    transition: all 0.3s ease;
    position: relative;
    overflow: hidden;
}

.card:hover {
    transform: translateY(-6px);
    border-color: #68A9F5;
    box-shadow: 0 12px 28px rgba(24, 90, 160, 0.15);
}

.card h2 {
    font-size: 32px;
    margin: 0 0 12px 0;
}

.card b {
    color: #123B69;
    font-size: 17px;
    font-weight: 700;
    min-height: 25px;
}

.card p {
    color: #64748B;
    font-size: 13px;
    line-height: 1.6;
    margin-top: 10px;
}

div.stButton > button {
    background: linear-gradient(135deg, #1266C5, #0879D5);
    color: white;
    border: none;
    border-radius: 12px;
    padding: 10px 18px;
    font-size: 14px;
    font-weight: 600;
    transition: all 0.3s ease;
    box-shadow: 0 4px 10px rgba(18, 102, 197, 0.15);
}

div.stButton > button:hover {
    background: linear-gradient(135deg, #084B96, #0565B5);
    color: white;
    transform: translateY(-2px);
    box-shadow: 0 7px 16px rgba(18, 102, 197, 0.25);
}


.footer {text-align:center;color:#718096;font-size:13px;}
/* HERO SECTION HEIGHT */
 {
    height: 400px !important;
    min-height: 400px !important;
    padding: 28px !important;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
 
</style>
""", unsafe_allow_html=True)

FEATURES = [
    ("📚", "Aptitude Learning", "Learn concepts and take aptitude tests."),
    ("🗣️", "Communication Skills", "Improve speaking, listening and professional communication."),
    ("🎤", "Interview Preparation", "Learn common HR and technical interview topics."),
    ("📄", "Resume Preparation", "Build a clear, professional student resume."),
    ("🤖", "AI Resume Analyzer", "Get feedback on your uploaded resume."),
    ("💻", "AI Mock Interview", "Answer interview questions and receive AI feedback."),
    ("💬", "AI Career Chatbot", "Ask career and placement preparation questions."),
    ("📖", "Vocabulary Trainer", "Learn useful English words for interviews."),
    ("👥", "AI Group Discussion", "Practice GD topics and receive feedback."),
    ("🧠", "Technical Question Bank", "Practice C, Python, Java, DBMS, SQL, CN, OOP and DSA."),
]

def back_button():
    if st.button("← Back to Dashboard", key=f"back_{st.session_state.selected_feature}"):
        st.session_state.selected_feature = ""
        st.rerun()

def show_ai_result(prompt, label="Get AI Feedback"):
    if st.button(label):
        with st.spinner("Preparing your response..."):
            st.markdown(ask_ai(prompt))

# ---------------- DATABASE SETUP ----------------

def create_database():
    conn = sqlite3.connect("prepnova_users.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        200000
    ).hex()


def register_user(name, email, password):
    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:
        conn = sqlite3.connect("prepnova_users.db")
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO users (name, email, password_hash, salt) VALUES (?, ?, ?, ?)",
            (name, email.lower().strip(), password_hash, salt)
        )

        conn.commit()
        conn.close()
        return True

    except sqlite3.IntegrityError:
        return False


def verify_user(email, password):
    conn = sqlite3.connect("prepnova_users.db")
    cursor = conn.cursor()

    cursor.execute(
        "SELECT name, password_hash, salt FROM users WHERE email = ?",
        (email.lower().strip(),)
    )

    user = cursor.fetchone()
    conn.close()

    if user:
        name, saved_hash, salt = user
        entered_hash = hash_password(password, salt)

        if hmac.compare_digest(entered_hash, saved_hash):
            return name

    return None


create_database()

# -------------------- HOME PAGE --------------------

if st.session_state.page == "Home":

    # COMPLETE HOME PAGE CSS
    st.markdown("""
    <style>

    .pn-hero {
        width: 100%;
        height: 430px;
        box-sizing: border-box;
        padding: 40px;
        border-radius: 22px;
        background: linear-gradient(
            135deg,
            #071D3B 0%,
            #104C91 55%,
            #0879D5 100%
        );
        display: flex;
        flex-direction: column;
        justify-content: center;
        box-shadow: 0 12px 30px rgba(10,45,90,0.18);
        overflow: hidden;
    }

    .pn-tag {
        display: inline-block;
        width: fit-content;
        padding: 10px 18px;
        border: 1px solid rgba(69,215,255,0.6);
        border-radius: 30px;
        color: #45D7FF;
        background: rgba(255,255,255,0.06);
        font-size: 12px;
        font-weight: 750;
        letter-spacing: 1.5px;
    }

    .pn-hero h1 {
        color: #FFFFFF;
        font-size: 43px;
        font-weight: 850;
        line-height: 1.2;
        margin-top: 28px;
        margin-bottom: 18px;
    }

    .pn-hero h1 span {
        color: #35D8FF;
    }

    .pn-subtitle {
        color: #FFFFFF;
        font-size: 19px;
        font-weight: 750;
        margin-bottom: 15px;
    }

    .pn-description {
        color: #E1EDFF;
        font-size: 15px;
        line-height: 1.8;
        font-weight: 400;
        max-width: 650px;
    }

    .pn-highlight {
        color: #45D7FF;
        font-size: 14px;
        font-weight: 800;
        letter-spacing: 2px;
        margin-top: 25px;
    }

    .pn-image-caption {
        text-align: center;
        color: #173568;
        font-size: 16px;
        font-weight: 750;
        padding: 8px;
    }

    </style>
    """, unsafe_allow_html=True)

    
    
   
 
# -------------------- HERO AREA --------------------

    hero_left, hero_right = st.columns([1.1, 0.9], gap="medium")

    with hero_left:
        import streamlit.components.v1 as components

        components.html("""
        <div style="
            height:430px;
            padding:35px;
            box-sizing:border-box;
            border-radius:22px;
            background:linear-gradient(135deg,#071D3B,#104C91,#0879D5);
            color:white;
            font-family:Arial,sans-serif;
            display:flex;
            flex-direction:column;
            justify-content:center;
        ">
            <div style="
                color:#45D7FF;
                font-size:12px;
                font-weight:bold;
                letter-spacing:1px;
                border:1px solid #45D7FF;
                border-radius:25px;
                padding:10px 15px;
                width:fit-content;
            ">
            🚀 PREPNOVA | LEARN • PRACTICE • SUCCEED
            </div>

            <h1 style="
            color:white;
            font-size:40px;
            line-height:1.2;
            margin:25px 0 15px;
            ">
            Build Your Skills.<br>
            Shape Your <span style="color:#35D8FF;">Future.</span>
            </h1>

            <h3 style="color:#EAF4FF;font-size:17px;">
            Your Journey Towards Career Success Starts Here.
            </h3>

            <p style="color:#E1EDFF;font-size:14px;line-height:1.7;">
            Strengthen your fundamentals, improve your
            communication, prepare your resume and practice
            interviews with AI-powered learning tools —
            all in one place.
            </p>

            <p style="
            color:#45D7FF;
            font-size:13px;
            font-weight:bold;
            letter-spacing:2px;
            margin-top:15px;
            ">
            LEARN • PRACTICE • ACHIEVE
            </p>
        </div>
        """, height=460, scrolling=False)

    with hero_right:
        st.markdown("""
        <style>
        [data-testid="stImage"] img {
        width: 100%;
        height: auto;
        object-fit: contain;
        border-radius: 22px;
        box-shadow: 0 10px 30px rgba(0,30,70,0.18);
        }
        </style>
        """, unsafe_allow_html=True)

        st.image(
            "assets/careercraft_student.png",
            use_container_width=True
        )

    

        st.markdown("""
        <style>
         @import url('https://fonts.googleapis.com/css2?family=Dancing+Script:wght@700&display=swap');
        </style>

        <div style="
        text-align:center;
        margin-top:10px;
        font-family:'Dancing Script',cursive;
        font-size:34px;
        font-weight:700;
        font-style:italic;
        line-height:1.15;
        color:#0879D5;
        ">
        ✨ Dream Big...<br>
        Achieve More... 🚀
        </div>
        """, unsafe_allow_html=True)

# START BUTTON
    if st.button(
        "🚀 Start Your Preparation →",
        type="primary",
        use_container_width=True,
        key="home_start_preparation"
    ):
        st.session_state.page = "Login"
        st.rerun()
# -------------------- STATISTICS --------------------

    st.write("")
    s1, s2, s3 = st.columns(3)

    with s1:
        st.markdown("""
        <div class="pn-stat">
            <h2>10+</h2>
            <p>📚 Learning Modules</p>
        </div>
        """, unsafe_allow_html=True)

    with s2:
        st.markdown("""
        <div class="pn-stat">
            <h2>Learn + Practice</h2>
            <p>⚡ Smart Learning Approach</p>
        </div>
        """, unsafe_allow_html=True)

    with s3:
        st.markdown("""
        <div class="pn-stat">
            <h2>AI Powered</h2>
            <p>🤖 Smart Career Assistance</p>
        </div>
        """, unsafe_allow_html=True)





# ---------------- LOGIN / SIGNUP PAGE ----------------

elif st.session_state.page == "Login":

    st.markdown("""
    <style>
    .login-header {
        text-align: center;
        padding: 20px;
    }
    .login-header h1 {
        color: #104C91;
        font-size: 38px;
    }
    .login-header p {
        color: #64748B;
        font-size: 16px;
    }
    </style>

    <div class="login-header">
        <h1>🚀 PrepNova</h1>
        <p>Learn • Practice • Succeed</p>
        <h2>Welcome to Your Career Journey!</h2>
    </div>
    """, unsafe_allow_html=True)

    left, center, right = st.columns([1, 1.5, 1])

    with center:

        login_tab, signup_tab = st.tabs(
            ["🔐 Login", "📝 Sign Up"]
        )


        with login_tab:
            st.subheader("Welcome Back!")

            email = st.text_input(
                "Email Address",
                key="login_email"
            )

            password = st.text_input(
                "Password",
                type="password",
                key="login_password"
            )

            if st.button(
                "Login",
                use_container_width=True,
                key="login_page_submit_btn"
            ):
                if not email.strip() or not password:
                    st.warning("Please enter email and password.")

                else:
                    user_name = verify_user(email, password)

                    if user_name:
                        st.session_state.logged_in = True
                        st.session_state.user_name = user_name
                        st.session_state.page = "Dashboard"
                        st.success("Login successful!")
                        st.rerun()

                    else:
                        st.error("Invalid email or password.")

        with signup_tab:
            st.subheader("Create Your Account")

            name = st.text_input(
                "Full Name",
                key="signup_name"
            )

            new_email = st.text_input(
                "Email Address",
                key="signup_email"
            )

            new_password = st.text_input(
                "Create Password",
                type="password",
                key="signup_password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password",
                key="confirm_password"
            )

            if st.button(
                "Create Account",
                use_container_width=True,
                key="signup_page_submit_btn"
            ):
                if not name.strip() or not new_email.strip() or not new_password or not confirm_password:
                    st.warning("Please fill in all fields.")

                elif "@" not in new_email or "." not in new_email.split("@")[-1]:
                    st.warning("Please enter a valid email address.")

                elif len(new_password) < 8:
                    st.warning("Password must contain at least 8 characters.")

                elif new_password != confirm_password:
                    st.error("Passwords do not match.")

                else:
                    success = register_user(
                        name,
                        new_email,
                        new_password
                    )

                    if success:
                        st.success("Account created successfully! Please Login.")
                    else:
                        st.error("This email is already registered.")

    st.divider()

    if st.button("⬅ Back to Home", key="login_back_home_btn"):
        st.session_state.page = "Home"
        st.rerun()

# -------------------- DASHBOARD --------------------
if st.session_state.logged_in and st.session_state.page == "Dashboard":
    if not st.session_state.selected_feature:
        st.markdown("""
        <div class="hero">
        
          <p>🚀 YOUR LEARNING SPACE</p>
          <h1>Welcome to PrepNova!</h1>
          <p>Build your skills, practice smarter and prepare for your career.</p>
        </div>
        """, unsafe_allow_html=True)
        st.subheader("🎯 Explore Our Features")
        for start in range(0, len(FEATURES), 3):
            cols = st.columns(3)
            for col, feature in zip(cols, FEATURES[start:start+3]):
                icon, name, desc = feature
                with col:
                    st.markdown(f'<div class="card"><h2>{icon}</h2><b>{name}</b><p>{desc}</p></div>', unsafe_allow_html=True)
                    if st.button("Open Module →", key=f"open_{name}", use_container_width=True):
                        st.session_state.selected_feature = name
                        st.rerun()
        st.divider()
        if st.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.page = "Home"
            st.session_state.selected_feature = ""
            st.session_state.user_name = ""
            st.rerun()

    # -------------------- 1. APTITUDE --------------------
       
       
    elif st.session_state.selected_feature == "Aptitude Learning":

        st.title("📚 Aptitude Learning")

        topics = [
            "Number System",
            "Percentages",
            "Profit and Loss",
            "Time and Work",
            "Time and Distance",
            "Simple Interest",
            "Logical Reasoning"
        ]

        st.markdown("""
        <div style="
            background: linear-gradient(135deg, #DCEBFF, #F0F6FF);
            border: 2px solid #8BB9F0;
            border-radius: 12px;
            padding: 15px 20px;
            margin: 15px 0;
        ">
            <h3 style="color:#104C91; margin:0;">
                🎯 Choose Your Topic
            </h3>
            <p style="color:#456789; margin:5px 0 0 0;">
                Select a topic and start learning.
            </p>
        </div>
        """, unsafe_allow_html=True)

        topic = st.selectbox(
            "Select Aptitude Topic",
            topics,
            label_visibility="collapsed"
        )

        mode = st.radio(
            "Learning Mode",
            ["Learn", "Practice"],
            horizontal=True
        )
        lessons = {
            "Number System": ("A number system classifies numbers.", [
                "Even numbers are divisible by 2.",
                "Prime numbers have exactly two factors.",
                "HCF is the greatest common factor.",
                "LCM is the smallest common multiple."
            ]),
            "Percentages": ("Percentage means a value out of 100.", [
                "Percentage = (Value / Total) × 100",
                "10% means divide by 10.",
                "25% = 1/4"
            ]),
            "Profit and Loss": ("CP is buying price and SP is selling price.", [
                "Profit = SP - CP",
                "Loss = CP - SP"
            ]),
            "Time and Work": ("Work completed per day is called one day's work.", [
                "One day's work = 1 / Total days",
                "Combined work = A's work + B's work"
            ]),
            "Time and Distance": ("Speed is distance travelled per unit time.", [
                "Speed = Distance / Time",
                "Distance = Speed × Time"
            ]),
            "Simple Interest": ("Simple Interest is calculated on the original principal.", [
                "SI = (P × R × T) / 100",
                "Amount = Principal + SI"
            ]),
            "Logical Reasoning": ("Logical reasoning tests patterns and relationships.", [
                "Check differences in number series.",
                "Alphabet positions: A=1 to Z=26."
            ])
        }
        if mode == "Learn":

            formulas = {
                
                "Number System": [
                    "HCF × LCM = Product of two numbers",
                    "Sum of first n natural numbers = n(n+1)/2",
                    "Sum of first n even numbers = n(n+1)",
                    "Sum of first n odd numbers = n²",
                    "Product of two consecutive numbers is always even",
                    "A number is divisible by 2 if its last digit is even",
                    "A number is divisible by 5 if its last digit is 0 or 5",
                    "A number is divisible by 10 if its last digit is 0"
                ],

                "Percentages": [
                    "Percentage = (Value / Total) × 100",
                    "x% of a number = (x / 100) × Number",
                    "Percentage change = (Change / Original) × 100"
                ],
                "Profit and Loss": [
                    "Profit = SP - CP",
                    "Loss = CP - SP",
                    "Profit % = (Profit / CP) × 100",
                    "Loss % = (Loss / CP) × 100"
                ],
                "Time and Work": [
                    "One day's work = 1 / Total days",
                    "Combined work = A's work + B's work",
                    "Time = Total work / Efficiency"
                ],
                "Time and Distance": [
                    "Speed = Distance / Time",
                    "Distance = Speed × Time",
                    "Time = Distance / Speed",
                    "km/h to m/s = × 5/18"
                ],
                "Simple Interest": [
                    "SI = (P × R × T) / 100",
                    "Amount = Principal + SI",
                    "Months to years = Months / 12"
                ],
                "Logical Reasoning": [
                    "Alphabet positions: A=1, B=2 ... Z=26",
                    "Number series: Check differences and patterns",
                    "Direction: Track every turn carefully"
                ]
            }

            examples = {
                "Number System": [
                    "Find HCF of 12 and 18.",
                    "Factors of 12 = 1, 2, 3, 4, 6, 12",
                    "Factors of 18 = 1, 2, 3, 6, 9, 18",
                    "Highest common factor = 6"
                ],
                "Percentages": [
                    "Find 25% of 400.",
                    "Formula = (Percentage / 100) × Number",
                    "= (25 / 100) × 400",
                    "Answer = 100"
                ],
                "Profit and Loss": [
                    "CP = ₹500, SP = ₹600. Find profit percentage.",
                    "Profit = 600 - 500 = ₹100",
                    "Profit % = (100 / 500) × 100",
                    "Answer = 20%"
                ],
                "Time and Work": [
                    "A completes work in 10 days. Find one day's work.",
                    "One day's work = 1 / Total days",
                    "= 1 / 10",
                    "Answer = 1/10"
                ],
                "Time and Distance": [
                    "A car travels 150 km in 3 hours. Find speed.",
                    "Speed = Distance / Time",
                    "= 150 / 3",
                    "Answer = 50 km/h"
                ],
                "Simple Interest": [
                    "P = ₹2000, R = 5%, T = 2 years.",
                    "SI = (P × R × T) / 100",
                    "= (2000 × 5 × 2) / 100",
                    "Answer = ₹200"
                ],
                "Logical Reasoning": [
                    "Find the next number: 3, 6, 9, 12, __",
                    "Step 1: Compare consecutive numbers.",
                    "Step 2: Each number increases by 3.",
                    "Answer = 15"
                ]
            }

            st.markdown("### 📖 Learn the Concept")
            st.caption("Understand the basics before attempting practice questions.")

            with st.container(border=True):
                st.subheader(f"📚 {topic}")
                intro, tips = lessons[topic]
                st.write(intro)

            st.markdown("### 🧮 Important Formulas")

            for formula in formulas[topic]:
                st.markdown(f"- {formula}")

            st.markdown("### 💡 Solved Example")

            with st.container(border=True):
                for i, step in enumerate(examples[topic]):
                    if i == len(examples[topic]) - 1:
                        st.success(f"✅ {step}")
                    else:
                        st.write(step)

            st.markdown("### ⭐ Important Tips")

            for tip in tips:
                st.markdown(f"- {tip}")

            st.markdown("### 🧠 Quick Knowledge Check")

            quick_questions = {
                "Number System": ("Which is the smallest prime number?", ["0", "1", "2", "3"], "2"),
                "Percentages": ("What is 10% of 500?", ["5", "25", "50", "100"], "50"),
                "Profit and Loss": ("CP = ₹100, SP = ₹120. What is the profit?", ["₹10", "₹20", "₹30", "₹40"], "₹20"),
                "Time and Work": ("A completes work in 5 days. One day's work?", ["1/2", "1/3", "1/5", "1/10"], "1/5"),
                "Time and Distance": ("Distance = 100 km, Time = 2 hours. Speed?", ["25", "40", "50", "60"], "50"),
                "Simple Interest": ("P = ₹1000, R = 10%, T = 1 year. SI?", ["₹50", "₹100", "₹150", "₹200"], "₹100"),
                "Logical Reasoning": ("Next number: 5, 10, 15, 20, __?", ["22", "25", "30", "35"], "25")
            }

            question, options, correct = quick_questions[topic]

            selected = st.radio(
                question,
                options,
                index=None,
                key=f"apt_quick_{topic}"
            )

            if st.button("Check My Answer", key=f"apt_check_{topic}"):
                if selected is None:
                    st.warning("Please select an answer.")
                elif selected == correct:
                    st.success("🎉 Correct! Excellent work.")
                else:
                    st.error(f"Not quite! Correct answer is {correct}.")

        else:
            qbank = {
                "Number System": [("Smallest prime number?", ["1","2","3","5"], "2"), ("HCF of 12 and 18?", ["2","3","6","9"], "6"), ("Which is even?", ["3","5","7","8"], "8"), ("LCM of 4 and 6?", ["8","10","12","24"], "12"), ("Which is divisible by 5?", ["22","31","45","48"], "45")],
                "Percentages": [("20% of 200?", ["20","30","40","50"], "40"), ("1/2 as a percentage?", ["25%","50%","75%","100%"], "50%"), ("10% of 500?", ["5","10","50","100"], "50"), ("0.25 as a percentage?", ["10%","20%","25%","50%"], "25%"), ("80 is what % of 100?", ["40%","60%","80%","100%"], "80%")],
                "Profit and Loss": [("CP ₹100, SP ₹120. Profit?", ["₹10","₹20","₹30","₹40"], "₹20"), ("CP ₹500, SP ₹400. Loss?", ["₹50","₹100","₹150","₹200"], "₹100"), ("Profit ₹20 on CP ₹100. Profit %?", ["10%","20%","30%","40%"], "20%"), ("CP and SP both ₹200. Result?", ["Profit","Loss","No profit no loss","None"], "No profit no loss"), ("CP ₹1000, profit 10%. SP?", ["₹1000","₹1050","₹1100","₹1200"], "₹1100")],
                "Time and Work": [("A finishes in 10 days. One day's work?", ["1/5","1/10","1/2","1/20"], "1/10"), ("A finishes in 5 days. One day's work?", ["1/2","1/3","1/5","1/10"], "1/5"), ("1/4 work per day. Days needed?", ["2","3","4","5"], "4"), ("A=1/10 and B=1/10 per day. Combined?", ["1/5","1/10","1/20","1/2"], "1/5"), ("If efficiency increases, time generally?", ["Increases","Decreases","Same","Zero"], "Decreases")],
                "Time and Distance": [("120 km in 2 hours. Speed?", ["40","50","60","80"], "60"), ("50 km/h for 2 hours. Distance?", ["50","100","150","200"], "100"), ("100 km at 25 km/h. Time?", ["2","3","4","5"], "4"), ("36 km/h in m/s?", ["5","10","15","20"], "10"), ("Formula for speed?", ["Time/Distance","Distance/Time","Distance×Time","None"], "Distance/Time")],
                "Simple Interest": [("P=1000, R=10%, T=1 year. SI?", ["₹50","₹100","₹150","₹200"], "₹100"), ("P=2000, SI=400. Amount?", ["₹2000","₹2200","₹2400","₹2600"], "₹2400"), ("P=500, R=10%, T=2 years. SI?", ["₹50","₹100","₹150","₹200"], "₹100"), ("Principal means?", ["Interest","Original money","Total amount","Rate"], "Original money"), ("Simple Interest formula?", ["P+R+T","(P×R×T)/100","P×R","P/T"], "(P×R×T)/100")],
                "Logical Reasoning": [("Next: 2,4,6,8,__?", ["9","10","11","12"], "10"), ("Next: A,C,E,G,__?", ["H","I","J","K"], "I"), ("Odd one out?", ["Apple","Mango","Banana","Carrot"], "Carrot"), ("Bird:Fly :: Fish:?", ["Run","Swim","Walk","Jump"], "Swim"), ("CAT=DBU, DOG=?", ["EPH","FPI","DNG","EOG"], "EPH")]
            }
            answers = {}
            for i, (question, options, correct) in enumerate(qbank[topic]):
                st.markdown(f"**Q{i+1}. {question}**")
                answers[i] = st.radio(f"Answer {i+1}", options, key=f"apt_{topic}_{i}", index=None, horizontal=True)
            if st.button("Submit Aptitude Test"):
                if any(v is None for v in answers.values()):
                    st.warning("Please answer all 5 questions.")
                else:
                    score = sum(answers[i] == qbank[topic][i][2] for i in range(5))
                    st.session_state[f"apt_score_{topic}"] = score
                    st.session_state[f"apt_answers_{topic}"] = answers
            if f"apt_score_{topic}" in st.session_state:
                score = st.session_state[f"apt_score_{topic}"]
                st.success(f"Your score: {score}/5")
                for i, item in enumerate(qbank[topic]):
                    st.write(f"Q{i+1}: Correct answer — {item[2]}")
                if st.button("Try Test Again", key=f"apt_retry_{topic}"):
                    del st.session_state[f"apt_score_{topic}"]
                    st.rerun()
        back_button()

    # -------------------- 2. COMMUNICATION --------------------
    elif st.session_state.selected_feature == "Communication Skills":
        st.title("🗣️ Communication Skills")
        content = {
            "Self Introduction": "A good self-introduction includes your name, education, skills, project or achievement, strengths and career goal. Keep it clear and around 45–60 seconds.",
            "Speaking Skills": "Speak at a steady pace, pronounce words clearly, use simple sentences and organize your answer with a beginning, key points and conclusion.",
            "Listening Skills": "Listen without interrupting, maintain attention, ask relevant follow-up questions and confirm important information.",
            "Interview Communication": "Understand the question, answer directly, support your answer with an example and stay polite and professional.",
            "Group Discussion": "Understand the topic, make relevant points, listen to others, avoid interrupting and help the group move toward a conclusion.",
            "Email Communication": "Use a clear subject, professional greeting, concise body, polite closing and check spelling before sending."
        }
        st.markdown("""
<div style="
    background: linear-gradient(90deg, #EAF3FF, #F4F8FF);
    padding: 14px 18px;
    border-left: 5px solid #1266C5;
    border-radius: 10px;
    margin-bottom: 10px;
">
    <h4 style="color:#123B69; margin:0;">
        🎯 Choose Your Topic
    </h4>
    <p style="color:#64748B; margin:4px 0 0 0; font-size:13px;">
        Select a topic and start improving your aptitude skills.
    </p>
</div>
""", unsafe_allow_html=True)
        topic = st.selectbox("Choose a topic", list(content.keys()))
        st.subheader(topic)
        st.write(content[topic])
        st.subheader("Practice")
        practice = {
            "Self Introduction": "Write a 5–6 sentence introduction about yourself.",
            "Speaking Skills": "Explain your final-year or mini project in one minute.",
            "Listening Skills": "Listen to a short news report and summarize its three main points.",
            "Interview Communication": "Answer: Why should we select you?",
            "Group Discussion": "Give two points for and two points against online education.",
            "Email Communication": "Write an email to your faculty requesting a project review meeting."
        }
        st.info(practice[topic])
        answer = st.text_area("Write your practice answer", key=f"comm_{topic}")
        if st.button("Get AI Feedback", key=f"comm_feedback_{topic}"):
            if answer.strip():
                with st.spinner("Reviewing your answer..."):
                    st.markdown(ask_ai(f"Act as a supportive placement communication coach. Give specific feedback on clarity, grammar, structure, confidence and improvements. Task: {practice[topic]}\nStudent answer: {answer}"))
            else:
                st.warning("Write your answer first.")
        back_button()

    # -------------------- 3. INTERVIEW PREPARATION --------------------
    
    elif st.session_state.selected_feature == "Interview Preparation":

        st.title("🎤 Interview Preparation")
        st.write("Learn common interview topics and practice your answers.")

        topics = {
            "Tell Me About Yourself": "Structure: present education, relevant skills, project/achievement, strengths and career goal.",
            "Strengths and Weaknesses": "Choose genuine strengths with examples. Explain how you are improving your weakness.",
            "Why Should We Hire You?": "Connect your skills, learning ability, projects and attitude to the role.",
            "Where Do You See Yourself?": "Explain your learning goals and how you want to contribute to the organization.",
            "Project Explanation": "Explain problem statement, objective, technologies, contribution, workflow and result.",
            "Teamwork": "Describe your role, communication and how your team achieved its goal.",
            "Problem Solving": "Explain the problem, possible solutions, selected approach and result.",
            "Time Management": "Explain how you prioritize tasks and complete work before deadlines.",
            "HR Interview Tips": "Be punctual, listen carefully, answer honestly and maintain professional body language.",
            "Technical Interview Tips": "Revise fundamentals, explain your reasoning and write readable code."
        }

        topic = st.selectbox("Select interview topic", list(topics.keys()))

        st.subheader(topic)
        st.info(topics[topic])

        question_keywords = {
            "Tell me about yourself.": [
                "education", "skills", "project", "strengths", "career", "goal"
            ],
            "What are your strengths and weaknesses?": [
                "strength", "weakness", "improve", "example", "learning"
            ],
            "Why should we hire you?": [
                "skills", "learning", "project", "team", "contribute"
            ],
            "Explain one project you have worked on.": [
                "problem", "objective", "technology", "role", "result"
            ],
            "Describe a challenge you solved.": [
                "problem", "challenge", "solution", "steps", "result"
            ]
        }

        st.markdown("### Practice Question")

        question = st.selectbox(
            "Choose a question",
            list(question_keywords.keys())
        )

        answer = st.text_area(
            "Type your answer",
            height=150,
            key="interview_answer"
        )

        if st.button("Evaluate My Answer"):

            if answer.strip():

                words = answer.lower().split()
                word_count = len(words)
                keywords = question_keywords[question]

                matched = [
                    word for word in keywords
                    if word in answer.lower()
                ]

                missing = [
                    word for word in keywords
                    if word not in answer.lower()
                ]

                # Rule-based score calculation
                length_score = min(word_count / 40, 1) * 4
                keyword_score = (len(matched) / len(keywords)) * 4
                structure_score = 2 if word_count >= 50 else (
                    1 if word_count >= 20 else 0
                )

                score = round(
                    length_score + keyword_score + structure_score
                )

                score = min(score, 10)

                st.session_state.interview_result = {
                    "score": score,
                    "word_count": word_count,
                    "matched": matched,
                    "missing": missing
                }

            else:
                st.warning("Please type your answer.")

        # Display evaluation result
        if "interview_result" in st.session_state:

            result = st.session_state.interview_result

            st.divider()
            st.subheader("📊 Your Evaluation Result")

            st.metric("Interview Score", f"{result['score']}/10")

            if result["score"] >= 8:
                st.success("Excellent! Your answer covers many important points.")
            elif result["score"] >= 5:
                st.info("Good attempt! You can improve your answer further.")
            else:
                st.warning("Your answer needs more detail and relevant points.")

            st.markdown("### ✅ Strengths")
            if result["matched"]:
                st.write("You included these relevant points:")
                st.write(", ".join(result["matched"]))
            else:
                st.write("Try including more relevant points from the question.")

            st.markdown("### ⚠️ Missing Points")
            if result["missing"]:
                st.write("Consider including:")
                st.write(", ".join(result["missing"]))
            else:
                st.write("You covered all the expected keywords.")

            st.markdown("### 💡 Improvement Suggestions")
            if result["word_count"] < 30:
                st.write("- Give a more detailed answer with examples.")
            else:
                st.write("- Keep your answer clear, structured and relevant.")

            st.write("- Use simple and professional English.")
            st.write("- Include real examples from your education or projects.")
            st.write("- Avoid repeating the same points.")

        back_button()

    # -------------------- 4. RESUME PREPARATION --------------------
    elif st.session_state.selected_feature == "Resume Preparation":
        st.title("📄 Resume Preparation")
        topics = {
            "Resume Structure": "Recommended sections: contact details, career objective or summary, education, skills, projects, internships, certifications and achievements.",
            "Career Objective": "Write 2–3 lines about your education, strongest relevant skills and the kind of entry-level opportunity you are seeking.",
            "Education": "Mention degree, college, university if relevant, graduation year and marks/CGPA accurately.",
            "Technical Skills": "List skills you can explain in an interview. Group them under programming languages, databases, tools and core subjects.",
            "Projects": "For each project, explain the problem, solution, technologies used and your individual contribution.",
            "Internships": "Mention organization, role, duration and measurable work or learning. Do not invent experience.",
            "Certifications": "Include relevant course name, issuing organization and completion date.",
            "Achievements": "Add awards, competitions, leadership and meaningful academic achievements.",
            "Resume Formatting": "Use consistent headings, readable fonts, bullet points and reverse chronological order. Keep it concise.",
            "Common Mistakes": "Avoid spelling errors, fake skills, unnecessary personal information, long paragraphs and inconsistent formatting."
        }
        topic = st.selectbox("Choose a resume topic", list(topics.keys()))
        st.subheader(topic)
        st.write(topics[topic])
        st.divider()
        st.subheader("Student Resume Builder")
        name = st.text_input("Full name", key="rb_name")
        email = st.text_input("Email", key="rb_email")
        phone = st.text_input("Phone", key="rb_phone")
        education = st.text_area("Education", key="rb_education", placeholder="B.Tech CSE, College, Year, CGPA")
        skills = st.text_area("Technical skills", key="rb_skills")
        projects = st.text_area("Projects", key="rb_projects")
        certifications = st.text_area("Certifications and achievements", key="rb_certs")
        objective = st.text_area("Career objective", key="rb_objective")
        if st.button("Generate Resume Text"):
            resume = f"""# {name}\n{email} | {phone}\n\n## Career Objective\n{objective}\n\n## Education\n{education}\n\n## Technical Skills\n{skills}\n\n## Projects\n{projects}\n\n## Certifications & Achievements\n{certifications}\n"""
            st.text_area("Your resume draft", resume, height=350)
            st.download_button("Download Resume Draft (.txt)", resume, file_name="PrepNova_Resume.txt", mime="text/plain")
        back_button()

    # -------------------- 5. AI RESUME ANALYZER --------------------
    
    elif st.session_state.selected_feature == "AI Resume Analyzer":

        st.title("🤖 AI Resume Analyzer")
        st.write(
            "Upload your PDF resume to receive professional feedback "
            "and suggestions for entry-level software roles."
        )

        st.info("Maximum file size: 10 MB | Maximum pages: 50")

        uploaded = st.file_uploader(
            "Upload your resume (PDF)",
            type=["pdf"],
            key="resume_upload"
        )

        if uploaded is not None:

            file_bytes = uploaded.getvalue()

            # 1. File size validation
            if len(file_bytes) == 0:
                st.error("The uploaded file is empty. Please upload a valid PDF.")

            elif len(file_bytes) > 10 * 1024 * 1024:
                st.error("File size exceeds 10 MB. Please upload a smaller PDF.")

            # 2. Check actual PDF format
            elif not file_bytes.startswith(b"%PDF-"):
                st.error("Invalid PDF file. Please upload a genuine PDF document.")

            elif PdfReader is None:
                st.error(
                    "PDF reader package is missing. "
                    "Install it using: pip install pypdf"
                )

            else:
                try:
                    reader = PdfReader(io.BytesIO(file_bytes))

                    # 3. Password protection validation
                    if reader.is_encrypted:
                        try:
                            decrypted = reader.decrypt("")
                        except Exception:
                            decrypted = 0

                        if not decrypted:
                            st.error(
                                "This PDF is password protected. "
                                "Please upload an unlocked PDF."
                            )
                            reader = None

                    if reader is not None:

                        # 4. Page count validation
                        if len(reader.pages) == 0:
                            st.error("This PDF contains no pages.")

                        elif len(reader.pages) > 50:
                            st.error(
                                "Your resume has too many pages. "
                                "Please upload a PDF with 50 pages or fewer."
                            )

                        else:
                            # 5. Extract text
                            resume_text = "\n".join(
                                page.extract_text() or ""
                                for page in reader.pages
                            ).strip()

                            if not resume_text:
                                st.warning(
                                    "No readable text was found. "
                                    "Your PDF may contain scanned images. "
                                    "Please upload a text-based PDF."
                                )

                            else:
                                st.success("Resume uploaded and text extracted successfully!")

                                with st.expander("Preview extracted resume text"):
                                    st.text(resume_text[:6000])

                                # 6. Resume analysis form
                                with st.form("resume_analysis_form"):

                                    target = st.text_input(
                                        "Target role (optional)",
                                        placeholder="Graduate Engineer Trainee / Software Developer"
                                    )

                                    submitted = st.form_submit_button(
                                        "🔍 Analyze My Resume",
                                        use_container_width=True
                                    )

                                if submitted:

                                    if len(resume_text.strip()) < 50:
                                        st.warning(
                                            "Not enough resume text was extracted. "
                                            "Please upload a complete resume."
                                        )

                                    else:
                                        resume_prompt = f"""
                                        Act as a professional resume reviewer
                                        for students applying for entry-level jobs.

                                        Analyze the following resume.

                                        Target role:
                                        {target.strip() or "Entry-level Software Developer"}

                                        Give feedback under these headings:

                                        1. Overall Resume Assessment
                                        2. Strengths
                                        3. Missing Sections
                                        4. Technical Skills Presentation
                                        5. Project Description Improvements
                                        6. Education Section Improvements
                                        7. Grammar and Formatting Suggestions
                                        8. ATS-Friendly Improvements
                                        9. Five Prioritized Actionable Suggestions

                                        Give practical, honest and beginner-friendly
                                        suggestions. Do not invent qualifications
                                        or experience.

                                        Resume:
                                        {resume_text[:12000]}
                                        """

                                        with st.spinner("Analyzing your resume..."):
                                            result = ask_ai(resume_prompt)

                                        st.subheader("📋 Resume Analysis")
                                        st.markdown(result)

                except Exception:
                    st.error(
                        "Could not read this PDF. "
                        "Please upload a valid, unlocked PDF file."
                    )

        back_button()


    
    # -------------------- 6. AI MOCK INTERVIEW --------------------

    elif st.session_state.selected_feature == "AI Mock Interview":

        st.title("💻 Mock Interview")
        st.write("Practice interview questions and evaluate your answers.")

        # Session state initialization
        if "mock_question" not in st.session_state:
            st.session_state.mock_question = ""

        if "mock_expected" not in st.session_state:
            st.session_state.mock_expected = []

        if "mock_feedback" not in st.session_state:
            st.session_state.mock_feedback = ""

        if "mock_history" not in st.session_state:
            st.session_state.mock_history = []

        # Question bank: category -> difficulty -> questions
        question_bank = {
            "HR": {
                "Beginner": [
                    ("Tell me about yourself.", ["education", "skills", "project", "goal"]),
                    ("What are your strengths?", ["strength", "hardworking", "learning", "example"])
                ],
                "Intermediate": [
                    ("How do you handle pressure?", ["pressure", "prioritize", "plan", "solution"]),
                    ("Describe a teamwork experience.", ["team", "communication", "role", "result"])
                ],
                "Advanced": [
                    ("How would you handle a disagreement with your manager?", ["listen", "understand", "communicate", "solution"]),
                    ("Why should we select you over other candidates?", ["skills", "experience", "learning", "contribute"])
                ]
            },
            "Python": {
                "Beginner": [
                    ("What are the main features of Python?", ["interpreted", "readable", "high level", "dynamic"]),
                    ("What is the difference between a list and a tuple?", ["mutable", "immutable", "list", "tuple"])
                ],
                "Intermediate": [
                    ("What is the difference between == and is?", ["value", "identity", "memory", "object"]),
                    ("What are Python decorators?", ["function", "wrapper", "modify", "behavior"])
                ],
                "Advanced": [
                    ("Explain Python generators.", ["yield", "iterator", "memory", "lazy"]),
                    ("What is the Global Interpreter Lock?", ["thread", "gil", "lock", "execution"])
                ]
            },
            "Java": {
                "Beginner": [
                    ("What are the features of Java?", ["object", "platform", "portable", "secure"]),
                    ("What is a class and an object?", ["class", "object", "blueprint", "instance"])
                ],
                "Intermediate": [
                    ("Explain method overloading and overriding.", ["overloading", "overriding", "compile", "runtime"]),
                    ("What is exception handling in Java?", ["try", "catch", "finally", "exception"])
                ],
                "Advanced": [
                    ("Explain multithreading in Java.", ["thread", "concurrent", "run", "synchronization"]),
                    ("What is the difference between HashMap and Hashtable?", ["synchronized", "null", "thread", "map"])
                ]
            },
            "C": {
                "Beginner": [
                    ("What are the basic data types in C?", ["int", "char", "float", "double"]),
                    ("What is a pointer in C?", ["address", "memory", "pointer", "variable"])
                ],
                "Intermediate": [
                    ("What is the difference between malloc and calloc?", ["memory", "allocation", "initialization", "calloc"]),
                    ("Explain the difference between structure and union.", ["structure", "union", "memory", "size"])
                ],
                "Advanced": [
                    ("What is a dangling pointer?", ["pointer", "memory", "freed", "invalid"]),
                    ("Explain dynamic memory allocation in C.", ["malloc", "calloc", "realloc", "free"])
                ]
            },
            "DBMS": {
                "Beginner": [
                    ("What is DBMS?", ["database", "manage", "data", "storage"]),
                    ("What is a primary key?", ["unique", "identify", "record", "null"])
                ],
                "Intermediate": [
                    ("Explain normalization.", ["redundancy", "tables", "dependency", "normalization"]),
                    ("What is the difference between primary key and foreign key?", ["unique", "reference", "table", "relationship"])
                ],
                "Advanced": [
                    ("Explain ACID properties.", ["atomicity", "consistency", "isolation", "durability"]),
                    ("What is database indexing?", ["index", "search", "performance", "query"])
                ]
            },
            "SQL": {
                "Beginner": [
                    ("What is SQL?", ["structured", "query", "database", "data"]),
                    ("What is the difference between DELETE and DROP?", ["delete", "rows", "drop", "table"])
                ],
                "Intermediate": [
                    ("Explain different types of joins.", ["inner", "left", "right", "join"]),
                    ("What is the difference between WHERE and HAVING?", ["where", "having", "group", "filter"])
                ],
                "Advanced": [
                    ("What are SQL window functions?", ["over", "partition", "rank", "rows"]),
                    ("How can you optimize a slow SQL query?", ["index", "explain", "query", "execution"])
                ]
            },
            "OOPs": {
                "Beginner": [
                    ("What are the four pillars of OOP?", ["encapsulation", "inheritance", "polymorphism", "abstraction"]),
                    ("What is inheritance?", ["parent", "child", "class", "reuse"])
                ],
                "Intermediate": [
                    ("Explain abstraction and encapsulation.", ["abstraction", "encapsulation", "hide", "implementation"]),
                    ("What is polymorphism?", ["many", "forms", "overloading", "overriding"])
                ],
                "Advanced": [
                    ("What is the difference between an interface and an abstract class?", ["interface", "abstract", "implementation", "methods"]),
                    ("Explain runtime polymorphism.", ["overriding", "runtime", "method", "object"])
                ]
            },
            "DSA": {
                "Beginner": [
                    ("What is the difference between an array and a linked list?", ["array", "linked", "memory", "insertion"]),
                    ("What is a stack?", ["lifo", "push", "pop", "top"])
                ],
                "Intermediate": [
                    ("Explain binary search and its time complexity.", ["sorted", "middle", "divide", "log"]),
                    ("What is a queue?", ["fifo", "enqueue", "dequeue", "front"])
                ],
                "Advanced": [
                    ("Explain how a binary search tree works.", ["left", "right", "node", "ordered"]),
                    ("What is the difference between BFS and DFS?", ["breadth", "depth", "queue", "stack"])
                ]
            }
        }

        col1, col2 = st.columns(2)

        with col1:
            category = st.selectbox(
                "Interview Category",
                list(question_bank.keys())
            )

        with col2:
            difficulty = st.selectbox(
                "Difficulty Level",
                ["Beginner", "Intermediate", "Advanced"]
            )

        if st.button("Generate Interview Question"):
            selected = random.choice(question_bank[category][difficulty])

            st.session_state.mock_question = selected[0]
            st.session_state.mock_expected = selected[1]
            st.session_state.mock_category = category
            st.session_state.mock_difficulty = difficulty
            st.session_state.mock_feedback = ""

            st.session_state.pop("mock_answer_box", None)

        if st.session_state.mock_question:

            st.divider()
            st.subheader("📝 Your Interview Question")
            st.info(st.session_state.mock_question)

            answer = st.text_area(
                "Type your answer",
                height=150,
                key="mock_answer_box"
            )

            if st.button("Submit Answer"):

                if answer.strip():

                    expected = st.session_state.mock_expected
                    answer_lower = answer.lower()

                    matched = [
                        word for word in expected
                        if word in answer_lower
                    ]

                    missing = [
                        word for word in expected
                        if word not in answer_lower
                    ]

                    score = round(
                        (len(matched) / len(expected)) * 10
                    )

                    feedback = f"""
### 📊 Interview Evaluation

**Score: {score}/10**

### ✅ Points Covered
{", ".join(matched) if matched else "No expected keywords identified."}

### ⚠️ Missing Points
{", ".join(missing) if missing else "All expected keywords covered!"}

### 💡 Suggestions
- Explain each concept clearly.
- Include a practical example.
- Use correct technical terminology.
- Keep your answer relevant to the question.
"""

                    st.session_state.mock_feedback = feedback

                    st.session_state.mock_history.append({
                        "question": st.session_state.mock_question,
                        "answer": answer,
                        "feedback": feedback,
                        "score": score
                    })

                else:
                    st.warning("Please enter your answer.")

            if st.session_state.mock_feedback:
                st.markdown(st.session_state.mock_feedback)

                if st.button("Next Question"):
                    st.session_state.mock_question = ""
                    st.session_state.mock_feedback = ""
                    st.session_state.mock_expected = []
                    st.session_state.pop("mock_answer_box", None)
                    st.rerun()

        if st.session_state.mock_history:

            with st.expander("📚 Previous Attempts"):

                for idx, item in enumerate(
                    st.session_state.mock_history[-5:], 1
                ):
                    st.markdown(f"**Attempt {idx}: {item['question']}")
                    st.write(f"Score: {item['score']}/10")
                    st.write(item["feedback"])
                    st.divider()

        if st.button("Start New Mock Interview"):
            st.session_state.mock_question = ""
            st.session_state.mock_expected = []
            st.session_state.mock_feedback = ""
            st.session_state.mock_history = []
            st.session_state.pop("mock_answer_box", None)
            st.rerun()

        back_button()

   
    # -------------------- 7. AI CAREER CHATBOT --------------------

   
    elif st.session_state.selected_feature == "AI Career Chatbot":

        st.title("🤖 AI Career Chatbot")
        st.write(
            "Your personal AI assistant for placement preparation, "
            "programming, resumes, interviews, projects and career planning."
        )

        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        col1, col2 = st.columns([5, 1])

        with col1:
            with st.form("career_chat_form", clear_on_submit=True):
                prompt = st.text_input(
                    "Ask your career question",
                    placeholder="Type your question here...",
                    label_visibility="collapsed"
                )
                submitted = st.form_submit_button(
                    "Send ➤",
                    use_container_width=True
                )

        with col2:
            if st.button("🗑️ Clear Chat", use_container_width=True):
                st.session_state.chat_history = []
                st.rerun()

        if submitted and prompt.strip():

            st.session_state.chat_history.append({
                "role": "user",
                "content": prompt.strip()
            })

            conversation = ""
            for msg in st.session_state.chat_history[-10:]:
                role = "Student" if msg["role"] == "user" else "PrepNova AI"
                conversation += f"\n{role}: {msg['content']}"

            ai_prompt = f"""
            You are PrepNova AI, a friendly placement preparation assistant.

            Help students with:
            - Career guidance
            - Programming and technical concepts
            - Resume preparation
            - Interview preparation
            - College projects
            - Communication skills

            Give clear, beginner-friendly and practical answers.
            If a question is unrelated to education or careers,
            politely guide the student back to these topics.

            Conversation:
            {conversation}
            """

            with st.spinner("PrepNova AI is thinking..."):
                reply = ask_ai(ai_prompt)

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": reply
            })

            st.rerun()

        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        back_button()

 
    # --------------------  VOCABULARY TRAINER --------------------
    elif st.session_state.selected_feature == "Vocabulary Trainer":

        st.title("📖 Vocabulary Trainer")
        st.caption("Build your English vocabulary for interviews and professional communication.")

        vocabulary = {
            "Beginner": [
                ("Achieve", "To successfully reach a goal.", "Accomplish", "Fail", "She worked hard to achieve her goal."),
                ("Brave", "Showing courage.", "Courageous", "Cowardly", "Be brave during your interview."),
                ("Calm", "Peaceful and relaxed.", "Relaxed", "Nervous", "Stay calm while answering questions."),
                ("Confident", "Believing in your abilities.", "Certain", "Doubtful", "She is confident about her skills."),
                ("Create", "To make something new.", "Produce", "Destroy", "I like to create new projects."),
                ("Improve", "To make something better.", "Enhance", "Worsen", "I want to improve my communication."),
                ("Honest", "Truthful and sincere.", "Genuine", "Dishonest", "Always be honest in an interview."),
                ("Quick", "Doing something in a short time.", "Fast", "Slow", "She is a quick learner."),
                ("Support", "To help someone.", "Assist", "Oppose", "My team members support each other."),
                ("Useful", "Helpful for a purpose.", "Helpful", "Useless", "Python is useful for automation.")
            ],

            "Intermediate": [
                ("Adaptable", "Able to adjust to new situations.", "Flexible", "Rigid", "I am adaptable to new environments."),
                ("Ambitious", "Having a strong desire to succeed.", "Determined", "Unmotivated", "I am ambitious about my career."),
                ("Efficient", "Working well without wasting time.", "Productive", "Inefficient", "She is an efficient team member."),
                ("Dedicated", "Committed to a task or purpose.", "Devoted", "Careless", "I am dedicated to learning programming."),
                ("Initiative", "The ability to act independently.", "Enterprise", "Inactivity", "I take initiative when solving problems."),
                ("Reliable", "Someone who can be trusted.", "Dependable", "Unreliable", "I am a reliable team member."),
                ("Collaborate", "To work together with others.", "Cooperate", "Compete", "We collaborate on college projects."),
                ("Prioritize", "To arrange tasks by importance.", "Rank", "Neglect", "I prioritize important tasks."),
                ("Overcome", "To successfully deal with a problem.", "Conquer", "Surrender", "I overcome challenges through practice."),
                ("Evaluate", "To judge or assess something.", "Assess", "Ignore", "We evaluate project performance.")
            ],

            "Advanced": [
                ("Articulate", "Able to express ideas clearly.", "Eloquent", "Inarticulate", "She is articulate during presentations."),
                ("Diligent", "Showing careful and persistent effort.", "Hardworking", "Lazy", "A diligent student practices regularly."),
                ("Innovative", "Introducing new ideas or methods.", "Creative", "Conventional", "We developed an innovative solution."),
                ("Resilient", "Able to recover from difficulties.", "Strong", "Fragile", "A resilient person learns from failure."),
                ("Proactive", "Taking action before problems occur.", "Initiative-taking", "Reactive", "I take a proactive approach to learning."),
                ("Meticulous", "Very careful about details.", "Thorough", "Careless", "She is meticulous in testing software."),
                ("Versatile", "Able to perform different tasks.", "Adaptable", "Limited", "A versatile developer learns many technologies."),
                ("Compelling", "Very interesting or convincing.", "Persuasive", "Unconvincing", "He gave a compelling presentation."),
                ("Pragmatic", "Focused on practical solutions.", "Practical", "Idealistic", "We need a pragmatic approach."),
                ("Substantiate", "To support a claim with evidence.", "Verify", "Disprove", "Substantiate your answer with examples.")
            ],

            "Interview Vocabulary": [
                ("Strength", "A quality that helps you perform well.", "Advantage", "Weakness", "Problem-solving is one of my strengths."),
                ("Weakness", "An area that needs improvement.", "Limitation", "Strength", "I am working to overcome my weakness."),
                ("Experience", "Knowledge gained through practice.", "Expertise", "Inexperience", "My project gave me practical experience."),
                ("Achievement", "Something successfully completed.", "Accomplishment", "Failure", "Winning first prize was an achievement."),
                ("Motivation", "The reason that encourages action.", "Inspiration", "Discouragement", "My motivation is to become a software developer."),
                ("Contribution", "Something given to help a group.", "Input", "Withdrawal", "I made a contribution to our project."),
                ("Leadership", "The ability to guide a team.", "Guidance", "Followership", "Leadership requires responsibility."),
                ("Commitment", "A promise or dedication to something.", "Dedication", "Neglect", "I show commitment to my goals."),
                ("Objective", "A specific goal to achieve.", "Target", "Aimlessness", "My objective is to improve my technical skills."),
                ("Qualification", "A skill, achievement or certificate.", "Credential", "Disqualification", "My qualifications include a computer science degree.")
            ],

            "Professional Communication": [
                ("Appreciate", "To recognize the value of something.", "Value", "Disregard", "I appreciate your valuable feedback."),
                ("Clarify", "To make something easier to understand.", "Explain", "Confuse", "Could you please clarify the question?"),
                ("Communicate", "To share information or ideas.", "Convey", "Conceal", "We communicate effectively as a team."),
                ("Feedback", "Information about performance.", "Response", "Silence", "I welcome constructive feedback."),
                ("Negotiate", "To discuss and reach an agreement.", "Bargain", "Disagree", "We negotiate to find a solution."),
                ("Professional", "Showing workplace standards and behaviour.", "Skilled", "Unprofessional", "Maintain professional behaviour."),
                ("Respond", "To reply to something.", "Answer", "Ignore", "Please respond to the email."),
                ("Schedule", "A planned list of activities or times.", "Timetable", "Disorganization", "I follow a daily study schedule."),
                ("Transparent", "Open and clear about information.", "Honest", "Secretive", "Transparent communication builds trust."),
                ("Concise", "Brief but clear.", "Brief", "Lengthy", "Give a concise answer in an interview.")
            ]
        }

        category = st.selectbox(
            "📚 Choose Vocabulary Category",
            list(vocabulary.keys())
        )

        words = vocabulary[category]

        st.markdown(f"### 📘 {category} Vocabulary")
        st.write(f"Total words available: **{len(words)}**")

        search_word = st.text_input("🔍 Search for a word")

        filtered_words = [
            word for word in words
            if search_word.lower() in word[0].lower()
        ]

        for word, meaning, synonym, antonym, example in filtered_words:
            with st.expander(f"📖 {word}"):
                st.markdown(f"**Meaning:** {meaning}")
                st.markdown(f"**Synonym:** {synonym}")
                st.markdown(f"**Antonym:** {antonym}")
                st.markdown(f"**Example:** {example}")

        if not filtered_words:
            st.info("No matching words found.")

        st.divider()
        st.markdown("### 🧠 Vocabulary Practice")

        practice_word = st.selectbox(
            "Choose a word to test yourself",
            [w[0] for w in words],
            key="vocab_practice_word"
        )

        selected_word = next(w for w in words if w[0] == practice_word)

        st.write(f"What is the meaning of **{practice_word}**?")

        options = [
            selected_word[1],
            "To avoid doing something.",
            "To create unnecessary problems.",
            "To forget important information."
        ]

        shuffled_options = options.copy()
        random.shuffle(shuffled_options)

        answer = st.radio(
            "Select the correct meaning",
            shuffled_options,
            index=None,
            key=f"vocab_answer_{category}_{practice_word}"
        )

        if st.button("Check Answer", key="vocab_check"):
            if answer is None:
                st.warning("Please select an answer.")
            elif answer == selected_word[1]:
                st.success("🎉 Correct! Excellent work.")
            else:
                st.error("Incorrect. Read the meaning again and try to remember it.")

        back_button()

    # -------------------- 9. AI GROUP DISCUSSION --------------------
    elif st.session_state.selected_feature == "AI Group Discussion":
        st.title("👥 AI Group Discussion Practice")
        topics = [
            "Is artificial intelligence helpful for students?",
            "Online education vs classroom education",
            "Social media: advantages and disadvantages",
            "Work from home vs work from office",
            "Should coding be taught from school?",
            "Is teamwork more important than individual talent?",
            "Electric vehicles: future of transportation",
        ]
        topic = st.selectbox("Choose a GD topic", topics)
        response = st.text_area("Write your opening statement or GD response", height=180)
        if st.button("Get GD Feedback"):
            if response.strip():
                with st.spinner("Evaluating your GD response..."):
                    st.markdown(ask_ai(f"Act as a group discussion evaluator for a college placement candidate. Topic: {topic}\nStudent response: {response}\nEvaluate relevance, clarity, structure, communication, balanced reasoning and respectful tone. Give a score out of 10 and actionable improvements. Do not claim to evaluate actual voice or body language from text."))
            else:
                st.warning("Write your response first.")
        st.subheader("Skills Evaluated in GD")
        st.markdown("- Communication and clarity\n- Relevance of ideas\n- Confidence reflected in structure\n- Listening and teamwork awareness\n- Leadership and ability to conclude")
        back_button()

    # -------------------- 10. TECHNICAL QUESTION BANK --------------------
    elif st.session_state.selected_feature == "Technical Question Bank":
        st.title("🧠 Technical Interview Question Bank")
        subject = st.selectbox("Choose subject", ["C", "Python", "Java", "DBMS", "SQL", "Computer Networks", "OOPs", "DSA"])
        banks = {
            "C": [("What is a pointer?", "A pointer is a variable that stores the memory address of another variable."), ("Difference between array and linked list?", "An array stores elements in contiguous memory; a linked list stores nodes connected using pointers."), ("What is a NULL pointer?", "A pointer that does not point to a valid object or memory location.")],
            "Python": [("What is Python?", "Python is a high-level, interpreted, general-purpose programming language."), ("Difference between list and tuple?", "Lists are mutable; tuples are immutable."), ("What is a dictionary?", "A mapping that stores key-value pairs.")],
            "Java": [("What is JVM?", "The Java Virtual Machine executes Java bytecode."), ("What is method overloading?", "Defining multiple methods with the same name but different parameter lists."), ("What is inheritance?", "A mechanism through which a class can acquire properties and behavior from another class.")],
            "DBMS": [("What is DBMS?", "Software used to store, manage and retrieve data in databases."), ("What is a primary key?", "A column or set of columns that uniquely identifies each row and cannot contain NULL."), ("What is normalization?", "Organizing database tables to reduce redundancy and improve data integrity.")],
            "SQL": [("What is SQL?", "Structured Query Language is used to define, query and manipulate relational databases."), ("Difference between WHERE and HAVING?", "WHERE filters rows before grouping; HAVING filters groups after aggregation."), ("What is a JOIN?", "A JOIN combines related rows from two or more tables.")],
            "Computer Networks": [("What is an IP address?", "A logical address used to identify a device on an IP network."), ("What is DNS?", "The Domain Name System translates domain names into IP addresses."), ("TCP vs UDP?", "TCP is connection-oriented and reliable; UDP is connectionless with lower overhead.")],
            "OOPs": [("What are the four pillars of OOP?", "Encapsulation, abstraction, inheritance and polymorphism."), ("What is encapsulation?", "Bundling data and methods and controlling access to internal state."), ("What is polymorphism?", "The ability to use a common interface for different underlying forms.")],
            "DSA": [("What is a data structure?", "A way of organizing data so it can be accessed and modified efficiently."), ("What is stack?", "A linear data structure that follows Last In, First Out."), ("What is binary search complexity?", "O(log n) time on sorted data with random access.")],
        }
        for idx, (question, answer) in enumerate(banks[subject], 1):
            with st.expander(f"Q{idx}. {question}"):
                st.write("**Answer:** " + answer)
        st.divider()
        st.subheader("Ask AI for More Questions")
        level = st.selectbox("Difficulty", ["Beginner", "Intermediate", "Advanced"], key="tech_level")
        if st.button("Generate 5 Questions"):
            with st.spinner("Generating questions..."):
                st.markdown(ask_ai(f"Generate 5 {level} technical interview questions with clear concise answers for the subject {subject}. Number them."))
        back_button()

# -------------------- FOOTER --------------------
st.divider()
st.markdown('<div class="footer">© 2026 PrepNova | Prepare Smart. Achieve More.</div>', unsafe_allow_html=True)
