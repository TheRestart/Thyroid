import csv
import json
import re
from pathlib import Path
from typing import Optional, List

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from thyroidapp.models import ThyroidRecord


def _to_bool(token: str) -> Optional[bool]:
    if token == "t":
        return True
    if token == "f":
        return False
    return None  # "?" 또는 빈칸

def _to_float(token: str) -> Optional[float]:
    token = token.strip()
    if token in ("", "?"):
        return None
    try:
        return float(token)
    except ValueError:
        return None

def _clean_str(token: str) -> Optional[str]:
    token = token.strip()
    if token in ("", "?"):
        return None
    return token

# 마지막 컬럼 예: "-[840801013]" / "A|C[850101999]"
DIAG_ID_RE = re.compile(r"^(?P<diag>[^\[]+)\[(?P<rid>[^\]]+)\]$")

# names 파일을 굳이 파싱하지 않고, 문서 정의 순서 고정
ATTR_ORDER = [
    "age", "sex",
    "on_thyroxine", "query_on_thyroxine", "on_antithyroid_medication",
    "sick", "pregnant", "thyroid_surgery", "i131_treatment",
    "query_hypothyroid", "query_hyperthyroid", "lithium", "goitre", "tumor",
    "hypopituitary", "psych",
    "tsh_measured", "tsh",
    "t3_measured", "t3",
    "tt4_measured", "tt4",
    "t4u_measured", "t4u",
    "fti_measured", "fti",
    "tbg_measured", "tbg",
    "referral_source",
    # 이후 1개 컬럼은 "diagnosis+record_id" 합쳐진 형태(콤마 없이 한 칸)
]

# 각 위치의 파서 지정(29개)
PARSERS = [
    _to_float,           # age
    _clean_str,          # sex

    _to_bool, _to_bool, _to_bool,
    _to_bool, _to_bool, _to_bool, _to_bool,
    _to_bool, _to_bool, _to_bool, _to_bool, _to_bool,
    _to_bool, _to_bool,

    _to_bool, _to_float,  # TSH measured, TSH
    _to_bool, _to_float,  # T3 measured, T3
    _to_bool, _to_float,  # TT4 measured, TT4
    _to_bool, _to_float,  # T4U measured, T4U
    _to_bool, _to_float,  # FTI measured, FTI
    _to_bool, _to_float,  # TBG measured, TBG

    _clean_str,           # referral_source
]

class Command(BaseCommand):
    help = "Load thyroid0387.data (and optionally .names) into DB. Can truncate first."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-file",
            required=True,
            help="Path to thyroid0387.data",
        )
        parser.add_argument(
            "--names-file",
            required=False,
            help="(Optional) Path to thyroid0387.names (not required; order is fixed)",
        )
        parser.add_argument(
            "--truncate",
            action="store_true",
            help="Delete all existing rows before load",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=2000,
            help="bulk_create batch size",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse only; do not write DB",
        )

    def handle(self, *args, **opts):
        data_path = Path(opts["data_file"])
        if not data_path.exists():
            raise CommandError(f"Data file not found: {data_path}")

        if opts.get("names_file"):
            names_path = Path(opts["names_file"])
            if not names_path.exists():
                raise CommandError(f"Names file not found: {names_path}")
            # 필요시 names 파일 파싱 추가 가능(현재는 고정 순서 사용)

        if opts["truncate"] and not opts["dry_run"]:
            self.stdout.write(self.style.WARNING("Truncating table..."))
            ThyroidRecord.objects.all().delete()

        self.stdout.write(self.style.NOTICE(f"Reading: {data_path}"))
        to_create: List[ThyroidRecord] = []

        # .data는 콤마(,) 구분. 마지막 컬럼은 "diag[id]" (쉼표 없음)
        with data_path.open("r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f, delimiter=",")
            line_no = 0
            for row in reader:
                line_no += 1
                # 공백 라인 skip
                if not row or (len(row) == 1 and row[0].strip() == ""):
                    continue

                # 앞의 29개 + 마지막 1개(진단+ID) → 합계 30 토큰이 정상
                if len(row) != 30:
                    # 간헐적 공백 때문에 split가 어긋나면 수동 split로 시도
                    raw = ",".join(row).strip()
                    parts = [p.strip() for p in raw.split(",")]
                    if len(parts) != 30:
                        raise CommandError(
                            f"[Line {line_no}] Expected 30 columns, got {len(row)}: {row}"
                        )
                    row = parts
                row = [c.strip() for c in row]

                data_fields = row[:29]
                diag_id = row[29]

                m = DIAG_ID_RE.match(diag_id)
                if not m:
                    raise CommandError(f"[Line {line_no}] Bad diagnosis/id token: {diag_id}")
                diagnosis = m.group("diag").strip()
                record_id = m.group("rid").strip()

                values = {}
                for i, (name, parse_fn, token) in enumerate(zip(ATTR_ORDER, PARSERS, data_fields)):
                    values[name] = parse_fn(token)

                obj = ThyroidRecord(
                    record_id=record_id,
                    diagnosis=diagnosis or "-",
                    age=values["age"],
                    sex=values["sex"],

                    on_thyroxine=values["on_thyroxine"],
                    query_on_thyroxine=values["query_on_thyroxine"],
                    on_antithyroid_medication=values["on_antithyroid_medication"],
                    sick=values["sick"],
                    pregnant=values["pregnant"],
                    thyroid_surgery=values["thyroid_surgery"],
                    i131_treatment=values["i131_treatment"],
                    query_hypothyroid=values["query_hypothyroid"],
                    query_hyperthyroid=values["query_hyperthyroid"],
                    lithium=values["lithium"],
                    goitre=values["goitre"],
                    tumor=values["tumor"],
                    hypopituitary=values["hypopituitary"],
                    psych=values["psych"],

                    tsh_measured=values["tsh_measured"],
                    tsh=values["tsh"],
                    t3_measured=values["t3_measured"],
                    t3=values["t3"],
                    tt4_measured=values["tt4_measured"],
                    tt4=values["tt4"],
                    t4u_measured=values["t4u_measured"],
                    t4u=values["t4u"],
                    fti_measured=values["fti_measured"],
                    fti=values["fti"],
                    tbg_measured=values["tbg_measured"],
                    tbg=values["tbg"],

                    referral_source=values["referral_source"],
                )
                to_create.append(obj)

        self.stdout.write(self.style.NOTICE(f"Parsed rows: {len(to_create)}"))

        if opts["dry_run"]:
            self.stdout.write(self.style.SUCCESS("Dry-run complete. No DB writes."))
            return

        batch = int(opts["batch_size"] or 2000)
        with transaction.atomic():
            ThyroidRecord.objects.bulk_create(to_create, batch_size=batch)

        self.stdout.write(self.style.SUCCESS(f"Inserted: {len(to_create)} rows"))
