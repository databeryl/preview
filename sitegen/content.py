"""Generic copy per theme. Always rendered under a "Sample content" label; never stated as fact.
Icon names refer to <symbol id> entries in assets/i.svg."""

STEPS = [("Enquire", "Call or WhatsApp to ask about batches."),
         ("Visit", "Meet the teacher and see the classroom."),
         ("Join", "Choose a batch that suits your schedule.")]

SAMPLES = {
    "academic": {
        "title": "Subjects & courses",
        "items": [("sigma", "Mathematics"), ("flask", "Science"), ("book", "English"), ("school", "School tuition"),
                  ("file", "Board exam prep"), ("pen", "Homework support")],
        "why": ["Focused attention for every student", "Regular practice and doubt-solving",
                "Parents kept informed of progress", "Convenient location in {area}"],
        "gallery": [("school", "Classroom"), ("book", "Study corner"), ("spark", "Events")],
    },
    "tech": {
        "title": "Courses",
        "items": [("laptop", "Computer basics"), ("chart", "MS Office"), ("keys", "Typing practice"),
                  ("globe", "Internet & email"), ("code", "Programming basics"), ("award", "Certification prep")],
        "why": ["Hands-on practice on computers", "Step-by-step learning for beginners",
                "Practical, job-oriented skills", "Convenient location in {area}"],
        "gallery": [("monitor", "Computer lab"), ("users", "Teaching"), ("spark", "Events")],
    },
    "language": {
        "title": "Programmes",
        "items": [("chat", "Spoken English"), ("book", "Grammar"), ("type", "Vocabulary"), ("mic", "Public speaking"),
                  ("case", "Interview practice"), ("file", "Exam preparation")],
        "why": ["Speaking practice in every class", "Friendly, confidence-building approach",
                "Batches for students and working adults", "Convenient location in {area}"],
        "gallery": [("chat", "Speaking sessions"), ("book", "Study material"), ("mic", "Events")],
    },
}


def sample_for(theme: str, area: str) -> dict:
    s = SAMPLES[theme]
    where = area or "your area"
    return {"title": s["title"], "items": s["items"], "gallery": s["gallery"], "steps": STEPS,
            "why": [w.format(area=where) for w in s["why"]]}
