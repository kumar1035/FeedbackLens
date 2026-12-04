"""CSV import: validate the uploaded file, then save reviews and create an AnalysisJob."""
import csv
import io
from datetime import date

from django.db import transaction

from .models import AnalysisJob, Review

REQUIRED_COLUMNS = ["review_id", "date", "city", "platform", "rating", "review_text"]
MAX_ROWS = 1000


class CSVImportError(Exception):
    """Raised with a list of human-readable problems; the view turns it into a 400 response."""

    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


def parse_csv(uploaded_file):
    """Return a list of validated row dicts, or raise CSVImportError."""
    try:
        text = uploaded_file.read().decode("utf-8-sig")  # utf-8-sig strips an Excel BOM
    except UnicodeDecodeError:
        raise CSVImportError(["File must be UTF-8 encoded CSV."])

    reader = csv.DictReader(io.StringIO(text))
    columns = [c.strip().lower() for c in (reader.fieldnames or [])]
    missing = [c for c in REQUIRED_COLUMNS if c not in columns]
    if missing:
        raise CSVImportError([f"Missing required column(s): {', '.join(missing)}. "
                            f"Expected: {','.join(REQUIRED_COLUMNS)}"])

    rows, errors, seen_ids = [], [], set()
    for line_no, raw in enumerate(reader, start=2):  # line 1 is the header
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        rid = row["review_id"]
        if not rid:
            errors.append(f"Line {line_no}: review_id is empty.")
            continue
        if rid in seen_ids:
            errors.append(f"Line {line_no}: duplicate review_id {rid} in file.")
            continue
        seen_ids.add(rid)
        try:
            row["date"] = date.fromisoformat(row["date"])
        except ValueError:
            errors.append(f"Line {line_no}: date '{row['date']}' is not YYYY-MM-DD.")
        try:
            row["rating"] = int(row["rating"])
            if not 1 <= row["rating"] <= 5:
                raise ValueError
        except ValueError:
            errors.append(f"Line {line_no}: rating '{row['rating']}' must be an integer 1-5.")
        rows.append(row)

    if not rows and not errors:
        errors.append("The CSV has no data rows.")
    if len(rows) > MAX_ROWS:
        errors.append(f"Too many rows: {len(rows)} (maximum is {MAX_ROWS}).")
    if errors:
        raise CSVImportError(errors[:20])  # cap the list so the response stays readable
    return rows


def import_reviews(uploaded_file):
    """Validate + save. Returns the new AnalysisJob. The worker process picks it up."""
    rows = parse_csv(uploaded_file)

    ids = [r["review_id"] for r in rows]
    existing = list(Review.objects.filter(review_id__in=ids).values_list("review_id", flat=True)[:5])
    if existing:
        raise CSVImportError([f"These review_ids were already imported: {', '.join(existing)}"])

    with transaction.atomic():
        job = AnalysisJob.objects.create(total_reviews=len(rows))
        Review.objects.bulk_create([
            Review(
                job=job,
                review_id=r["review_id"],
                date=r["date"],
                city=r["city"],
                platform=r["platform"],
                rating=r["rating"],
                review_text=r["review_text"],
            )
            for r in rows
        ])
    return job
