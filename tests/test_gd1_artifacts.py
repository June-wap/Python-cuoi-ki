"""Kiểm tra tĩnh bộ bàn giao; không mô phỏng engine SQL Server."""
import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(read("database/schema_manifest.json"))
        cls.ddl = read("database/02_create_tables.sql")
        cls.blocks = dict(re.findall(r"CREATE TABLE dbo\.(\w+) \((.*?)\n    \);", cls.ddl, re.S))

    def test_required_deliverables_are_nonempty(self):
        for n in range(1, 12):
            files = list((ROOT / "docs").glob(f"{n:02d}_*.md"))
            self.assertEqual(len(files), 1, n)
            self.assertGreater(files[0].stat().st_size, 500)
        for path in ["README.md", "requirements.txt", ".env.example", ".gitignore"]:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_nine_modules_have_all_requested_fields(self):
        text = read("docs/03_functional_requirements.md")
        sections = re.split(r"\n## FR-\d+", text)[1:]
        self.assertEqual(len(sections), 9)
        for section in sections:
            for label in ["Mục tiêu", "Actor", "Input", "Processing Logic", "Output", "Business Rules", "Error Handling", "Dependencies", "Acceptance Criteria"]:
                self.assertIn(f"**{label}:**", section)

    def test_use_cases_roles_and_screen_specs(self):
        uc = read("docs/05_use_cases.md")
        self.assertEqual(len(re.findall(r"^## UC-\d+", uc, re.M)), 15)
        for role in ["ADMINISTRATOR", "ORGANIZER", "PARTICIPANT"]:
            self.assertIn(role, uc)
        screens = re.split(r"\n## UI-\d+", read("docs/09_ui_design.md"))[1:]
        self.assertEqual(len(screens), 11)
        for screen in screens:
            for label in ["Mục đích", "Layout", "UI Components", "Fields", "Buttons", "Table Columns", "User Actions", "Validation Rules", "Permissions", "Navigation"]:
                self.assertIn(f"**{label}:**", screen)
            self.assertIn("```text", screen)

    def test_all_tables_columns_and_constraints_match_contract(self):
        self.assertEqual(set(self.blocks), set(self.schema))
        self.assertEqual(len(self.blocks), 11)
        for name, spec in self.schema.items():
            block = self.blocks[name]
            for column, typ, nullable, default, note in spec["columns"]:
                expected = f"{column} {typ} {'NULL' if nullable else 'NOT NULL'}"
                self.assertIn(expected, block, (name, column))
                if default:
                    self.assertIn(f"DF_{name}_{column} DEFAULT ({default})", block)
            for constraint in spec["constraints"]:
                self.assertIn(constraint, block, (name, constraint))
            actual_columns = re.findall(r"^    (\w+) (?!PK_|FK_|UQ_|CK_)(?:BIGINT|INT|BIT|NVARCHAR|DATETIME2|DECIMAL|UNIQUEIDENTIFIER|BINARY|ROWVERSION)\b", block, re.M)
            self.assertEqual(actual_columns, [c[0] for c in spec["columns"]])

    def test_foreign_keys_reference_existing_candidate_keys_in_order(self):
        created = []
        for name, block in self.blocks.items():
            local = {c[0]: c[1] for c in self.schema[name]["columns"]}
            for cols, target, target_cols in re.findall(r"FOREIGN KEY \(([^)]+)\) REFERENCES dbo\.(\w+)\(([^)]+)\)", block):
                self.assertIn(target, created, (name, target))
                left = [c.strip() for c in cols.split(",")]
                right = [c.strip() for c in target_cols.split(",")]
                self.assertEqual(len(left), len(right))
                remote = {c[0]: c[1].replace(" IDENTITY(1,1)", "") for c in self.schema[target]["columns"]}
                for a, b in zip(left, right):
                    self.assertEqual(local[a].replace(" IDENTITY(1,1)", ""), remote[b])
                keys = re.findall(r"(?:PRIMARY KEY|UNIQUE) \(([^)]+)\)", self.blocks[target])
                self.assertIn(right, [[c.strip() for c in k.split(",")] for k in keys])
            created.append(name)

    def test_dictionary_and_erd_cover_all_schema_entities(self):
        dictionary = read("docs/08_database_dictionary.md")
        erd = read("docs/diagrams/erd.mmd")
        for name, spec in self.schema.items():
            self.assertIn(f"## {name}\n", dictionary)
            self.assertIn(f"    {name} {{", erd)
            for column, typ, *_ in spec["columns"]:
                self.assertIn(f"| {column} | {typ} |", dictionary)

    def test_issuance_and_event_integrity_are_declarative(self):
        tickets = self.blocks["Tickets"]
        self.assertIn("UNIQUE (RegistrationDetailId, Ordinal)", tickets)
        self.assertIn("CHECK (Ordinal >= 1 AND Ordinal <= DetailQuantity)", tickets)
        self.assertIn("FOREIGN KEY (RegistrationDetailId, EventId, TicketTypeId, DetailQuantity)", tickets)
        self.assertIn("REFERENCES dbo.RegistrationDetails(RegistrationDetailId, EventId, TicketTypeId, Quantity)", tickets)
        self.assertIn("UNIQUE (TicketCode)", tickets)
        self.assertIn("UNIQUE (QRTokenHash)", tickets)
        self.assertIn("UNIQUE (TicketId)", self.blocks["CheckIns"])
        self.assertIn("FOREIGN KEY (TicketId, EventId)", self.blocks["CheckIns"])

    def test_money_and_time_types_and_stable_ids(self):
        for name, spec in self.schema.items():
            self.assertIn(f"PRIMARY KEY ({spec['columns'][0][0]})", self.blocks[name])
            for column, typ, *_ in spec["columns"]:
                self.assertNotIn("FLOAT", typ)
                if column.endswith("At"):
                    self.assertEqual(typ, "DATETIME2(3)")
                if column in ["Price", "UnitPrice", "Amount", "TotalAmount"]:
                    self.assertEqual(typ, "DECIMAL(18,2)")

    def test_indexes_and_safe_bootstrap(self):
        indexes = read("database/03_constraints_indexes.sql")
        for name, spec in self.schema.items():
            for idx, cols, where in spec["indexes"]:
                self.assertIn(f"INDEX {idx} ON dbo.{name} ({cols}) {where}", indexes)
                for col in cols.split(", "):
                    self.assertIn(col, [c[0] for c in spec["columns"]])
        self.assertIn("CREATE UNIQUE INDEX UX_Payments_OnePaid", indexes)
        self.assertIn("WHERE Status = N'Paid'", indexes)
        for file in (ROOT / "database").glob("*.sql"):
            # Reject destructive statements, ignoring comments.
            text = re.sub(r"--[^\n]*|/\*.*?\*/", "", file.read_text(encoding="utf-8"), flags=re.S)
            self.assertIsNone(re.search(r"\b(DROP|TRUNCATE|DELETE)\b", text, re.I), file)
        seed = read("database/04_seed_data.sql")
        emails = re.findall(r"N'([^'\s]+@[^'\s]+)'", seed)
        self.assertTrue(emails)
        self.assertTrue(all(email.endswith("@example.invalid") for email in emails))
        self.assertEqual(seed.count("INSERT dbo.Users(Email,DisplayName,Role,IsActive)"), 3)
        self.assertIn("BEGIN TRANSACTION", seed)
        self.assertNotIn("IDENTITY_INSERT", seed)
        self.assertIn("N'ADMINISTRATOR',0", seed)
        self.assertIn("N'ORGANIZER',0", seed)
        self.assertIn("N'PARTICIPANT',0", seed)

    def test_transaction_examples_rollback_and_are_opt_in(self):
        sql = read("database/05_transaction_examples.sql")
        self.assertRegex(sql, r"@RunReserveExample BIT\s*=\s*0")
        self.assertRegex(sql, r"@RunCheckInExample BIT\s*=\s*0")
        self.assertGreaterEqual(sql.count("UPDLOCK,HOLDLOCK"), 5)
        self.assertEqual(sql.count("BEGIN TRY"), sql.count("BEGIN CATCH"))
        self.assertIn("ROLLBACK TRANSACTION", sql)
        self.assertIn("SET XACT_ABORT ON", sql)
        self.assertIn("HASHBYTES('SHA2_256'", sql)

    def test_test_plan_traces_every_module(self):
        plan = read("docs/10_test_plan.md")
        rows = re.findall(r"^\| TC-\d+ \| (.*?) \|", plan, re.M)
        self.assertEqual(len(rows), 30)
        for i in range(1, 10):
            self.assertTrue(any(f"FR-{i:02}" in row for row in rows))
        for label in ["Cạnh tranh vé cuối", "QR trùng", "Sai sự kiện", "Vé bị hủy", "Rollback giỏ hàng"]:
            self.assertIn(label, plan)

    def test_diagrams_have_expected_types(self):
        expected = {"erd": "erDiagram", "use_case": "flowchart", "architecture": "flowchart", "registration_flow": "flowchart", "ticket_generation_flow": "flowchart", "checkin_flow": "flowchart", "registration_sequence": "sequenceDiagram", "checkin_sequence": "sequenceDiagram"}
        actual = {p.stem for p in (ROOT / "docs/diagrams").glob("*.mmd")}
        self.assertEqual(actual, set(expected))
        for stem, kind in expected.items():
            self.assertTrue(read(f"docs/diagrams/{stem}.mmd").startswith(kind))

    def test_document_relative_links_resolve(self):
        for file in [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]:
            text = file.read_text(encoding="utf-8")
            for href in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if "://" in href or href.startswith("#"):
                    continue
                target = href.split("#")[0]
                self.assertTrue((file.parent / target).resolve().exists(), (file, href))

    def test_stack_and_package_scaffold(self):
        requirements = read("requirements.txt").lower()
        for package in ["pyside6", "sqlalchemy", "pyodbc", "qrcode", "opencv-python", "reportlab", "matplotlib", "pytest", "pyinstaller"]:
            self.assertIn(package, requirements)
        for package in ["config", "db", "models", "repositories", "services", "ui", "utils"]:
            self.assertTrue((ROOT / "src" / package / "__init__.py").exists())

    def test_python_source_compiles(self):
        for folder in ["src", "tests", "tools"]:
            for source in (ROOT / folder).rglob("*.py"):
                if "node_modules" in source.parts:
                    continue
                ast.parse(source.read_text(encoding="utf-8"), filename=str(source))


if __name__ == "__main__":
    unittest.main()
