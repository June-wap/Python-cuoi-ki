"""GD2: sinh ORM tường minh từ manifest GD1; không thực thi DDL hay sửa database."""
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / "database/schema_manifest.json").read_text(encoding="utf-8"))
names = {"Users":"User", "Events":"Event", "EventOrganizers":"EventOrganizer", "TicketTypes":"TicketType", "Registrations":"Registration", "RegistrationDetails":"RegistrationDetail", "Tickets":"Ticket", "Payments":"Payment", "CheckIns":"CheckIn", "RegistrationStatusHistory":"RegistrationStatusHistory", "AuditLogs":"AuditLog"}
lines = ['"""ORM GD2 — map đúng manifest/DDL GD1; không dùng create_all trong ứng dụng."""',
 'from sqlalchemy import Column, BigInteger, Integer, Identity, FetchedValue, UniqueConstraint, ForeignKeyConstraint, CheckConstraint, Index, MetaData, text',
 'from sqlalchemy.dialects.mssql import NVARCHAR, DATETIME2, DECIMAL, BIT, ROWVERSION, BINARY, UNIQUEIDENTIFIER',
 'from sqlalchemy.orm import DeclarativeBase, relationship', '', 'class Base(DeclarativeBase):', '    metadata = MetaData(naming_convention={"pk": "PK_%(table_name)s"})', '']
for table, spec in manifest.items():
    cls = names[table]
    lines += [f'class {cls}(Base):', f'    __tablename__ = "{table}"']
    for i, (name, sqltype, nullable, default, _) in enumerate(spec['columns']):
        raw = sqltype.replace(' IDENTITY(1,1)', '')
        if raw == 'BIGINT': typ = 'BigInteger'
        elif raw == 'INT': typ = 'Integer'
        elif raw == 'NVARCHAR(MAX)': typ = 'NVARCHAR(None)'
        elif raw.startswith('DATETIME2'): typ = 'DATETIME2(precision=3)'
        elif raw == 'UNIQUEIDENTIFIER': typ = 'UNIQUEIDENTIFIER(as_uuid=True)'
        else: typ = raw
        args = [typ]
        if 'IDENTITY' in sqltype: args += ['Identity(start=1, increment=1)']
        if i == 0: args += ['primary_key=True']
        args += [f'nullable={nullable!r}']
        if default: args += [f'server_default=text({default!r})']
        if name == 'RowVersion': args += ['server_default=FetchedValue()', 'server_onupdate=FetchedValue()']
        lines += [f"    {name} = Column({', '.join(args)})"]
    lines += ['    __table_args__ = (']
    for con in spec['constraints']:
        cname = con.split()[1]
        if ' FOREIGN KEY ' in con:
            local, target, remote = re.search(r'FOREIGN KEY \((.*?)\) REFERENCES dbo\.(\w+)\((.*?)\)', con).groups()
            args = repr([a.strip() for a in local.split(',')]) + ', ' + repr([f'dbo.{target}.{a.strip()}' for a in remote.split(',')])
            lines += [f'        ForeignKeyConstraint({args}, name={cname!r}),']
        elif ' UNIQUE ' in con:
            cols = re.search(r'UNIQUE \((.*?)\)', con).group(1)
            lines += [f"        UniqueConstraint({', '.join(repr(a.strip()) for a in cols.split(','))}, name={cname!r}),"]
        elif ' CHECK ' in con:
            expr = con.split(' CHECK (', 1)[1][:-1]
            lines += [f'        CheckConstraint({expr!r}, name={cname!r}),']
    for index, columns, where in spec['indexes']:
        opts = ', unique=True' if index.startswith('UX_') else ''
        if where: opts += f', mssql_where=text({where.removeprefix("WHERE ")!r})'
        lines += [f"        Index({index!r}, {', '.join(repr(c.strip()) for c in columns.split(','))}{opts}),"]
    lines += [f'        {{"schema": "dbo"}},', '    )', '    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}', '']
lines += [
 'User.registrations = relationship(Registration, viewonly=True)',
 'Event.ticket_types = relationship(TicketType, viewonly=True)',
 'Event.organizers = relationship(EventOrganizer, viewonly=True)',
 'Registration.details = relationship(RegistrationDetail, viewonly=True)',
 'Registration.payments = relationship(Payment, viewonly=True)',
 'Registration.history = relationship(RegistrationStatusHistory, viewonly=True)',
 'RegistrationDetail.tickets = relationship(Ticket, viewonly=True)',
 'Ticket.check_in = relationship(CheckIn, uselist=False, viewonly=True)', '']
(root / 'src/models/entities.py').write_text('\n'.join(lines), encoding='utf-8')
print('Generated 11 ORM entities without changing GD1 schema.')
