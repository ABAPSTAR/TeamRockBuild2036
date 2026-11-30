"""Short plain-language notes on GST provisions used for retrieval (RAG) in the Notice Agent.

IMPORTANT: these are simplified summaries written for a prototype. Provisions are amended often (e.g. Section 74A
replaced Sections 73/74 from FY 2024-25). Always verify against the current Act, Rules and notifications.
"""
DISCLAIMER = ("Simplified summaries for a prototype, not legal advice. Verify every reference against the current "
              "CGST Act/Rules and notifications, and have a CA or advocate review before filing.")

PROVISIONS = [
    {"id": "s16-1-2", "source": "CGST Act, 2017, Section 16(1)-(2)", "title": "Eligibility and conditions for taking input tax credit",
     "keywords": "itc eligibility invoice receipt goods services tax paid return gstr-2b appear supplier furnished details wrongly availed ineligible",
     "text": "A registered person may take credit of input tax on goods or services used in the course or furtherance of business. Main conditions: "
             "possession of a tax invoice or debit note (or other prescribed document), receipt of the goods or services, the tax charged has actually been paid "
             "to the government by the supplier, the recipient has furnished the return under Section 39, and (from 1 January 2022) the invoice details have been "
             "furnished by the supplier and communicated to the recipient, i.e. the invoice appears in the recipient's GSTR-2B."},
    {"id": "s16-4", "source": "CGST Act, 2017, Section 16(4)", "title": "Time limit for taking input tax credit",
     "keywords": "time limit deadline 30 november financial year annual return late claim barred itc",
     "text": "Input tax credit on an invoice or debit note cannot be taken after 30 November following the end of the financial year to which the invoice or debit note pertains, "
             "or the date of furnishing the relevant annual return, whichever is earlier. Check the applicable extensions notified for specific years."},
    {"id": "r36-4", "source": "CGST Rules, 2017, Rule 36(4)", "title": "ITC only on invoices reflected in GSTR-2B",
     "keywords": "rule 36 gstr-2b gstr-2a provisional auto-drafted statement availed excess mismatch reversal",
     "text": "From 1 January 2022 input tax credit can be availed only for invoices and debit notes whose details are reflected in the recipient's GSTR-2B for the period. "
             "Credit claimed in GSTR-3B beyond what is reflected in GSTR-2B is exposed to reversal with interest."},
    {"id": "r37", "source": "CGST Rules, 2017, Rule 37", "title": "Reversal of ITC if supplier is not paid within 180 days",
     "keywords": "180 days payment supplier reversal interest re-avail non-payment",
     "text": "If the recipient has not paid the supplier within 180 days from the date of the invoice, the input tax credit availed must be reversed with interest. "
             "It can be availed again once the payment is made to the supplier."},
    {"id": "s17-5", "source": "CGST Act, 2017, Section 17(5)", "title": "Blocked credits",
     "keywords": "blocked credit motor vehicles food beverages club membership personal consumption not eligible itc",
     "text": "Certain credits are blocked even if invoices match, for example motor vehicles for most uses, food and beverages, outdoor catering, club memberships, "
             "and goods or services for personal consumption, subject to the exceptions listed in the section. A GSTR-2B match does not make a blocked credit eligible."},
    {"id": "s39", "source": "CGST Act, 2017, Section 37, 39 and 38", "title": "Returns: GSTR-1, GSTR-3B and the auto-drafted ITC statement",
     "keywords": "gstr-1 gstr-3b gstr-2b statement outward supplies monthly return filing auto-drafted",
     "text": "Suppliers report outward supplies in GSTR-1 (or IFF). Recipients file monthly GSTR-3B (Section 39). GSTR-2B is a static monthly statement of input tax credit available to the "
             "recipient, generated from the returns filed by suppliers. Supplier-side errors are corrected by the supplier through amendments in a later GSTR-1."},
    {"id": "s50", "source": "CGST Act, 2017, Section 50", "title": "Interest on delayed payment and on wrongly availed ITC",
     "keywords": "interest 18 24 per cent delayed payment wrongly availed utilised excess itc penalty rate",
     "text": "Interest is payable on tax paid late (18% per annum as notified). Where input tax credit is wrongly availed and utilised, interest is payable at a higher notified rate (24% per annum) "
             "on the amount wrongly utilised. Paying the tax with interest voluntarily (Form DRC-03) is often the way to close an issue early."},
    {"id": "s61-r99", "source": "CGST Act, 2017, Section 61; CGST Rules, Rule 99", "title": "Scrutiny of returns (ASMT-10 / ASMT-11)",
     "keywords": "scrutiny asmt-10 asmt-11 discrepancy notice reply explanation 30 days return mismatch gstr-3b gstr-1",
     "text": "If the proper officer finds discrepancies in a return, a notice in Form GST ASMT-10 informs the taxpayer. The taxpayer may accept the discrepancy and pay the tax and interest, "
             "or explain it, by filing a reply in Form ASMT-11 within 30 days of being informed (or such further time as permitted). A clear reconciliation with supporting documents is the usual reply."},
    {"id": "s73-74", "source": "CGST Act, 2017, Sections 73, 74 and 74A", "title": "Show cause notice for tax short paid or ITC wrongly availed",
     "keywords": "show cause notice scn drc-01 section 73 section 74 74a demand tax not paid short paid erroneously refunded wrongly availed itc fraud suppression penalty",
     "text": "A show cause notice can be issued where tax has not been paid or short paid, or input tax credit has been wrongly availed or utilised. Sections 73 (non-fraud) and 74 (fraud or suppression) apply "
             "to earlier periods; Section 74A applies from financial year 2024-25. If the taxpayer pays the tax with interest within 30 days of a Section 73 notice, proceedings can be concluded without penalty. "
             "Time limits for issuing notices and orders differ by section; verify the limits that apply to the period in the notice."},
    {"id": "r142", "source": "CGST Rules, 2017, Rule 142", "title": "Notices and orders: DRC-01, DRC-03, DRC-06",
     "keywords": "drc-01 drc-06 drc-03 drc-07 reply show cause summary payment voluntary order demand rule 142",
     "text": "A notice under Sections 73/74 is accompanied by a summary in Form DRC-01. The taxpayer replies to the show cause notice in Form DRC-06. Voluntary payment of tax and interest is made through Form DRC-03 "
             "and intimated to the officer. An order is summarised in Form DRC-07."},
    {"id": "tax-head", "source": "CGST Act, 2017, Section 77; IGST Act, 2017, Section 19", "title": "Tax paid under the wrong head (CGST/SGST vs IGST)",
     "keywords": "wrong head igst cgst sgst place of supply intra inter state tax paid wrongly refund",
     "text": "Where tax is paid under the wrong head, the supplier must follow the procedure in Section 77 (CGST) or Section 19 (IGST) to correct it. "
             "The recipient's credit follows the tax head actually paid and shown in GSTR-2B, so a head mismatch usually has to be fixed by the supplier."},
    {"id": "reply-guide", "source": "Drafting guidance (not a statute)", "title": "How to structure a reply to a GST notice",
     "keywords": "reply draft structure facts documents annexure reconciliation personal hearing deadline extension",
     "text": "A good reply: quotes the notice reference and period, states the facts briefly, attaches a reconciliation and supporting documents (invoices, GSTR-2B extract, payment proof), "
             "responds to each point raised, cites the relevant provisions, and requests a personal hearing. Note the deadline in the notice and ask for more time in writing if documents need longer to collect."},
]
