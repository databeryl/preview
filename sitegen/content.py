"""Generic copy per theme. Always rendered under a "Sample content" label; never stated as fact."""

SAMPLES = {
    "academic": {
        "title": "Subjects & courses",
        "items": ["School tuition", "Mathematics", "Science", "English", "Board exam preparation",
                  "Homework support"],
        "why": ["Focused attention for every student", "Regular practice and doubt-solving",
                "Parents kept informed of progress", "Convenient location in {area}"],
    },
    "tech": {
        "title": "Courses",
        "items": ["Computer basics", "MS Office", "Typing practice", "Internet & email",
                  "Programming basics", "Certification preparation"],
        "why": ["Hands-on practice on computers", "Step-by-step learning for beginners",
                "Practical, job-oriented skills", "Convenient location in {area}"],
    },
    "language": {
        "title": "Programmes",
        "items": ["Spoken English", "Grammar", "Vocabulary", "Public speaking", "Interview practice",
                  "Exam preparation"],
        "why": ["Speaking practice in every class", "Friendly, confidence-building approach",
                "Batches for students and working adults", "Convenient location in {area}"],
    },
}


def sample_for(theme: str, area: str) -> dict:
    s = SAMPLES[theme]
    where = area or "your area"
    return {"title": s["title"], "items": s["items"], "why": [w.format(area=where) for w in s["why"]]}
