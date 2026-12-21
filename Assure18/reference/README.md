# Official IS18 templates

Assure18 fills in the official IS18 templates, but this project does not include them. The audit report template is
marked for internal Queensland Government use, so each organisation downloads the current versions itself from the
[Information security annual return page](https://www.forgov.qld.gov.au/information-technology/queensland-government-enterprise-architecture-qgea/qgea-directions-and-guidance/qgea-policies-standards-and-guidelines/information-security-annual-return) on the Queensland Government's For government website, or asks
its Cyber Security Unit contact.

Put them here:

    reference/data-submission-template/   the annual return data submission template (.xlsx)
    reference/audit-report-template/      the ISMS assurance audit report template (.docx)

Everything else works without them, and the Reports page says when a template is missing. When a new template is
published, replace the old file and check the exported spreadsheet before you submit it.

`tools/check_exports.py` needs both templates; it says so and stops if they aren't here.
