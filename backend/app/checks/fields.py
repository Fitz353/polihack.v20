"""The extracted-field keys the checks read (`ExtractedField.field_key`).

This is the contract for document reading: the extraction step must produce these keys, with dates as ISO
YYYY-MM-DD. Which document a value came from (and so whose name it is) is the document's type and party.
"""

HOLDER_NAME = "holder.full_name"  # ID card: the person the card belongs to
EXPIRY_DATE = "document.expiry_date"  # ID card
ISSUE_DATE = "document.issue_date"  # documents valid for a period from issue
OWNER_NAME = "owner.full_name"  # property title, land registry extract
AREA_M2 = "property.area_m2"  # property title, land registry extract
AREA_TYPE = "property.area_type"  # e.g. "useful", "built": areas compare only within one type
CADASTRAL_NUMBER = "property.cadastral_number"  # property title, land registry extract
MORTGAGE = "property.mortgage"  # land registry extract: "yes" / "no" (or the mortgage's text)
