"""Per-domain copy, photos and generic sample sections.

Everything here except the labels is rendered under a "Sample content" / "Sample photo" tag and is
never stated as fact. Icon names refer to <symbol id> entries in assets/i.svg; photo files are the
compressed outputs of tools/optimize-images.ps1 in assets/.
To add a domain: add an entry to DOMAINS + SAMPLES, message templates in templates/messages/<domain>/,
photos in images/ + tools/optimize-images.ps1, and a palette in site.css ([data-theme=<theme>]).
"""

DOMAINS = {
    "coaching": {
        "find_title": "How parents could find you on Google",
        "why_title": "Why choose us",
        "steps_title": "How admission works",
        "faq_enquire": "How do I enquire about admission?",
        "enquiry_text": "Hi, I'd like to know more about admission at {name}.",
        "hero": "ph-library",                       # -800.jpg / -1376.jpg, 1376x768
        "feature": ("ph-student-640.jpg", 640, 794, "a smiling student with notes and a tablet"),
        "chips": [("book", "Regular practice"), ("spark", "Doubt-solving")],
        "gallery": [("ph-group-800.jpg", 800, 537, "Learning together"),
                    ("ph-library-800.jpg", 800, 447, "Study space"),
                    ("ph-study-720.jpg", 720, 720, "Digital learning")],
        "steps": [("Enquire", "Call or WhatsApp to ask about batches."),
                  ("Visit", "Meet the teacher and see the classroom."),
                  ("Join", "Choose a batch that suits your schedule.")],
    },
    "food": {
        "find_title": "How customers could find you on Google",
        "why_title": "Why dine with us",
        "steps_title": "How to visit",
        "faq_enquire": "How do I book a table or order?",
        "enquiry_text": "Hi, I'd like to know about today's menu and table availability at {name}.",
        "hero": "ph-food-hero",
        "feature": ("ph-food-feature-640.jpg", 640, 794, "a vegetarian thali"),
        "chips": [("leaf", "Fresh daily"), ("users", "Family friendly")],
        "gallery": [("ph-food-family-800.jpg", 800, 537, "Family dining"),
                    ("ph-food-kitchen-800.jpg", 800, 537, "Freshly made"),
                    ("ph-food-spread-720.jpg", 720, 720, "Local favourites")],
        "steps": [("Call or WhatsApp", "Ask about today's menu, tables or takeaway."),
                  ("Visit", "Find us easily with Google Maps."),
                  ("Enjoy", "Fresh, hot food served with care.")],
    },
}

SAMPLES = {
    "academic": {
        "title": "Subjects & courses",
        "items": [("sigma", "Mathematics"), ("flask", "Science"), ("book", "English"), ("school", "School tuition"),
                  ("file", "Board exam prep"), ("pen", "Homework support")],
        "why": ["Focused attention for every student", "Regular practice and doubt-solving",
                "Parents kept informed of progress", "Convenient location in {area}"],
    },
    "tech": {
        "title": "Courses",
        "items": [("laptop", "Computer basics"), ("chart", "MS Office"), ("keys", "Typing practice"),
                  ("globe", "Internet & email"), ("code", "Programming basics"), ("award", "Certification prep")],
        "why": ["Hands-on practice on computers", "Step-by-step learning for beginners",
                "Practical, job-oriented skills", "Convenient location in {area}"],
    },
    "language": {
        "title": "Programmes",
        "items": [("chat", "Spoken English"), ("book", "Grammar"), ("type", "Vocabulary"), ("mic", "Public speaking"),
                  ("case", "Interview practice"), ("file", "Exam preparation")],
        "why": ["Speaking practice in every class", "Friendly, confidence-building approach",
                "Batches for students and working adults", "Convenient location in {area}"],
    },
    "food": {
        "title": "Menu highlights",
        "items": [("bowl", "Thali"), ("flame", "South Indian"), ("utensils", "North Indian"),
                  ("leaf", "Maharashtrian specials"), ("cup", "Chai & beverages"), ("spark", "Sweets & desserts")],
        "why": ["Freshly prepared food", "Clean, family-friendly seating",
                "Quick service for families and groups", "Convenient location in {area}"],
    },
}


def domain_copy(domain: str, name: str) -> dict:
    d = dict(DOMAINS[domain])
    d["enquiry_text"] = d["enquiry_text"].format(name=name)
    return d


def sample_for(theme: str, area: str, domain: str = "coaching") -> dict:
    s = SAMPLES[theme]
    where = area or "your area"
    dm = DOMAINS[domain]
    return {"title": s["title"], "items": s["items"], "gallery": dm["gallery"], "steps": dm["steps"],
            "why": [w.format(area=where) for w in s["why"]]}
