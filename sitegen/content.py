"""Generic copy per theme. Always rendered under a "Sample content" label; never stated as fact."""

STEPS = [("Enquire", "Call or WhatsApp to ask about batches."),
         ("Visit", "Meet the teacher and see the classroom."),
         ("Join", "Choose a batch that suits your schedule.")]

SAMPLES = {
    "academic": {
        "title": "Subjects & courses",
        "items": [("📐", "Mathematics"), ("🔬", "Science"), ("📖", "English"), ("🏫", "School tuition"),
                  ("📝", "Board exam prep"), ("✏️", "Homework support")],
        "why": ["Focused attention for every student", "Regular practice and doubt-solving",
                "Parents kept informed of progress", "Convenient location in {area}"],
        "gallery": [("🏫", "Classroom"), ("📚", "Study corner"), ("🎉", "Events")],
    },
    "tech": {
        "title": "Courses",
        "items": [("💻", "Computer basics"), ("📊", "MS Office"), ("⌨️", "Typing practice"),
                  ("🌐", "Internet & email"), ("🧩", "Programming basics"), ("🎓", "Certification prep")],
        "why": ["Hands-on practice on computers", "Step-by-step learning for beginners",
                "Practical, job-oriented skills", "Convenient location in {area}"],
        "gallery": [("💻", "Computer lab"), ("👩‍🏫", "Teaching"), ("🎉", "Events")],
    },
    "language": {
        "title": "Programmes",
        "items": [("🗣️", "Spoken English"), ("📚", "Grammar"), ("🔤", "Vocabulary"), ("🎤", "Public speaking"),
                  ("💼", "Interview practice"), ("📝", "Exam preparation")],
        "why": ["Speaking practice in every class", "Friendly, confidence-building approach",
                "Batches for students and working adults", "Convenient location in {area}"],
        "gallery": [("🗣️", "Speaking sessions"), ("📚", "Study material"), ("🎤", "Events")],
    },
}


def sample_for(theme: str, area: str) -> dict:
    s = SAMPLES[theme]
    where = area or "your area"
    return {"title": s["title"], "items": s["items"], "gallery": s["gallery"], "steps": STEPS,
            "why": [w.format(area=where) for w in s["why"]]}
