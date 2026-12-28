"""Known skills and topics: used for suggestions and to spot them in listings.

Each name maps to other spellings that mean the same thing.
"""

SKILLS: dict[str, list[str]] = {
    "Python": [], "JavaScript": [], "TypeScript": [], "Java": [], "C++": [], "C#": [],
    "Go": ["Golang"], "Rust": [], "PHP": [], "Ruby": [], "Swift": [], "Kotlin": [], "SQL": [],
    "HTML": [], "CSS": [], "React": ["React.js", "ReactJS"], "Vue": ["Vue.js"], "Angular": [],
    "Next.js": [], "Node.js": ["Node", "NodeJS"], "Django": [], "FastAPI": [], "Flask": [],
    "Spring Boot": ["Spring Framework"], ".NET": [], "GraphQL": [], "PostgreSQL": ["Postgres"], "MySQL": [],
    "MongoDB": [], "Redis": [], "Docker": [], "Kubernetes": ["K8s"], "AWS": ["Amazon Web Services"],
    "Azure": [], "Google Cloud": ["GCP"], "Terraform": [], "Linux": [], "Git": [], "CI/CD": [],
    "pandas": [], "NumPy": [], "PyTorch": [], "TensorFlow": [], "Machine learning": ["ML"],
    "Data analysis": ["data analytics"], "Statistics": [], "Tableau": [], "Power BI": [],
    "Excel": ["spreadsheets", "Microsoft Excel", "MS Excel"], "Figma": [], "UX design": ["UX", "user experience"],
    "UI design": ["UI", "interface design"], "Graphic design": [], "Photoshop": ["Adobe Photoshop"],
    "Illustrator": ["Adobe Illustrator"], "Accessibility": ["accessible", "a11y"], "Testing": ["QA"],
    "Product management": [], "Project management": [], "Agile": ["Scrum"], "Marketing": [],
    "SEO": [], "Copywriting": [], "Content writing": [], "Social media": [], "Sales": [],
    "Customer support": ["customer service"], "Accounting": ["bookkeeping"],
    "Financial modeling": ["financial modelling"], "Research": [], "Grant writing": [],
    "Public speaking": [], "Teaching": ["tutoring"], "Translation": [],
}

# Offered as skills too. A job with one of these in its title needs a fluent speaker.
LANGUAGES = """
Afrikaans Albanian Amharic Arabic Armenian Assamese Asturian Aymara Azerbaijani Basque Belarusian Bengali Bosnian Bulgarian
Burmese Cantonese Catalan Chinese Croatian Czech Danish Dutch Estonian Filipino Finnish French Fulah Galician Georgian
German Greek Guaraní Gujarati Hausa Hebrew Hindi Hungarian Icelandic Igbo Indonesian Irish Italian Japanese Javanese
Kabuverdianu Kannada Kaqchikel Kazakh Khmer Kinyarwanda Korean Kurdish Kyrgyz Lao Latvian Lithuanian Luo Luxembourgish
Macedonian Malay Malayalam Maltese Mandarin Maori Māori Mapudungun Marathi Mongolian Nahuatl Nepali Norwegian Occitan
Oromo Pashto Persian Polish Portuguese Punjabi Quechua Romanian Russian Serbian Shona Sindhi Sinhala Slovak Slovenian
Somali Spanish Swahili Swedish Tagalog Taiwanese Tajik Tamil Telugu Thai Tibetan Tigrinya Turkish Ukrainian Urdu Uzbek
Vietnamese Welsh Wolof Xhosa Yoruba Zulu
""".split() + ["Haitian Creole", "K'iche'", "Sign Language"]

INTERESTS: dict[str, list[str]] = {
    "AI": ["artificial intelligence", "machine learning"],
    "Climate": ["sustainability", "renewable", "energy", "environment", "environmental"],
    "Health": ["healthcare", "medical", "medicine", "biotech"],
    "Education": ["learning platform", "teaching", "schools", "edtech"],
    "Finance": ["fintech", "banking", "payments"],
    "Gaming": ["games", "game"],
    "Arts": ["art", "music", "film", "culture", "creative"],
    "Social impact": ["nonprofit", "non-profit", "NGO", "charity", "community"],
    "Science": ["scientific", "physics", "biology", "chemistry"],
    "Startups": ["startup", "start-up", "founders", "early-stage"],
    "Security": ["cybersecurity"],
    "Open source": ["open-source"],
    "Travel": ["tourism"],
    "Food": ["agriculture", "restaurants"],
}

# Shown when the listings themselves give nothing to suggest.
COMMON_SKILLS = ["Python", "Excel", "JavaScript", "Project management", "Figma", "Marketing"]
