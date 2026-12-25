"""Small database-neutral schema helpers used during DocType synchronization.

Frappe creates numeric columns as NOT NULL by default.  A few optional numeric
fields in this app must remain nullable so unsuccessful imports can store a
blank measurement rather than an invented zero.  The original controllers used
MariaDB's SHOW COLUMNS/MODIFY COLUMN statements directly; this helper keeps the
same behavior while using Frappe's metadata and SQLite schema APIs.
"""

from __future__ import annotations


def _value(row, *names, default=None):
    """Read a value from either a mapping or a Frappe dictionary/object."""
    for name in names:
        if isinstance(row, dict) and name in row:
            return row[name]
        if hasattr(row, name):
            return getattr(row, name)
    return default


def _field_definition(field):
    from frappe.database.schema import get_definition

    return get_definition(
        field.fieldtype,
        precision=field.precision,
        length=field.length,
        options=getattr(field, "options", None),
    )


def _rebuild_sqlite_column(table_name, fieldname, definition):
    """Rebuild a SQLite table with one nullable, default-free column.

    SQLite cannot ALTER COLUMN.  Frappe's own rebuild_table preserves indexes,
    constraints, triggers and rows while replacing the table definition.
    """
    from frappe.database.sqlite.database import get_column_definition, rebuild_table

    import frappe

    rows = frappe.db.sql(
        "SELECT * FROM pragma_table_info(%s)",
        (table_name,),
        as_dict=True,
        _skip_sqlite_transpilation=True,
    )
    names = []
    definitions = []
    found = False
    for row in rows:
        name = _value(row, "name")
        names.append(name)
        if name.lower() == fieldname.lower():
            found = True
            definitions.append(f"`{name}` {definition} NULL DEFAULT NULL")
        else:
            definitions.append(get_column_definition(row))
    if not found:
        raise RuntimeError(f"Column {fieldname} does not exist in {table_name}")
    rebuild_table(table_name, definitions, names)


def ensure_nullable_column(doctype, fieldname):
    """Make an optional numeric DocType field nullable without inventing data.

    Returns True when the schema was changed and False when it was already in
    the desired state.  No document values are updated or deleted.
    """
    import frappe

    table_name = f"tab{doctype}"
    rows = frappe.db.get_table_columns_description(table_name)
    column = next(
        (
            row
            for row in rows
            if str(_value(row, "name", default="")).lower() == fieldname.lower()
        ),
        None,
    )
    if column is None:
        raise RuntimeError(f"Column {fieldname} does not exist in {table_name}")

    not_nullable = _value(column, "not_nullable")
    if not_nullable is None:
        not_nullable = _value(column, "Null", default="YES") == "NO"
    default = _value(column, "default", "Default")
    if not not_nullable and default in (None, "NULL", "null"):
        return False

    field = frappe.get_meta(doctype).get_field(fieldname)
    definition = _field_definition(field)
    if not definition:
        raise RuntimeError(f"No database definition for {doctype}.{fieldname}")

    if frappe.db.db_type == "sqlite":
        _rebuild_sqlite_column(table_name, fieldname, definition)
    elif frappe.db.db_type == "mariadb":
        frappe.db.sql_ddl(
            f"ALTER TABLE `{table_name}` MODIFY COLUMN `{fieldname}` "
            f"{definition} NULL DEFAULT NULL"
        )
    elif frappe.db.db_type == "postgres":
        frappe.db.sql_ddl(
            f'ALTER TABLE "{table_name}" ALTER COLUMN "{fieldname}" DROP NOT NULL'
        )
        frappe.db.sql_ddl(
            f'ALTER TABLE "{table_name}" ALTER COLUMN "{fieldname}" DROP DEFAULT'
        )
    else:
        raise RuntimeError(f"Unsupported database type: {frappe.db.db_type}")
    return True
