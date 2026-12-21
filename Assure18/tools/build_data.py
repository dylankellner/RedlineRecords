"""Builds the evidence catalogue, ASD Essentials library and criterion-to-evidence links.

Run from the project folder:  python3 tools/build_data.py
"""
import json
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "library"

# id | business area | what to ask for
EVIDENCE = """
isms-scope|Governance|ISMS scope statement (approved)
policy|Governance|Information security policy and topic policies, signed and current
publish|Governance|Proof policies were published or acknowledged by staff
minutes|Governance|Security committee and audit and risk committee papers and minutes
roles|Governance|Security roles, delegations and role descriptions
context|Governance|Context analysis and stakeholder or obligations register
objectives|Governance|Security objectives and progress reports
resourcing|Governance|Security budget and staffing plan
uplift|Governance|Approved cyber uplift plan and progress
attest|Governance|Endorsement, attestation, annual report extract and annual return receipt
mgmtreview|Governance|ISMS management review agenda, papers and actions
audit|Governance|Internal audit programme, audit reports and auditor appointments
corrective|Governance|Corrective action and improvement register, including last year's findings
docreg|Governance|ISMS document register with version and approval history
metrics|Cyber security|Security metrics reports and follow-up actions
riskmethod|Risk|Risk assessment and treatment method, appetite and acceptance criteria
riskreg|Risk|Security and enterprise risk registers with owners and review dates
soa|Risk|Statement of Applicability and risk treatment plan with owner approvals
exceptions|Risk|Exceptions and departures register with approvals and expiry dates
assurance|Cyber security|System assurance plan, assessment and penetration test reports
systems|ICT operations|System register with business impact levels and owners
assets|ICT operations|Asset inventory (hardware, software, data) and discovery tool output
incidentplan|Cyber security|Incident response plan and procedures
incidents|Cyber security|Incident register, post-incident reviews and reports sent to authorities
exercise|Cyber security|Cyber incident simulation: plan, attendance, report and actions
threat|Cyber security|Threat intelligence sources, advisories received and actions taken
logging|Cyber security|Logging standard, SIEM source list, retention and log protection settings
detection|Cyber security|Detection rules, alert triage records and coverage reviews
vulnscan|ICT operations|Vulnerability scan schedule and recent reports
patching|ICT operations|Patch compliance reports showing release and applied dates
unsupported|ICT operations|List of unsupported or legacy technology and how each is treated
baseline|ICT operations|Hardening baselines, configuration exports and drift reports
appcontrol|ICT operations|Application control policy export and event samples
office|ICT operations|Office macro, browser and application hardening settings export
change|ICT operations|Change management procedure and sample change records
backup|ICT operations|Backup schedule, access settings and immutability configuration
restore|ICT operations|Restore test and disaster recovery exercise results
continuity|ICT operations|Business continuity and disaster recovery plans, capacity and redundancy
network|ICT operations|Network diagrams, segmentation and firewall rule review
filtering|ICT operations|Email and web filtering, malware protection and data loss prevention settings
endpoint|ICT operations|Endpoint, mobile and remote working standards and configuration
crypto|ICT operations|Encryption and key management policy and configuration
accessproc|Identity and access|Access control standard, joiner, mover and leaver records
accessreview|Identity and access|Access review records for the period, including privileged accounts
privileged|Identity and access|Privileged account list, admin workstation and just-in-time settings
mfa|Identity and access|MFA and authentication policy export, including legacy protocol settings
secrets|Identity and access|Service account, secret vault and credential scanning records
training|People and culture|Awareness and role training completion records and course content
hr|People and culture|Screening, employment terms, confidentiality, discipline and exit records
suppliers|Procurement|Supplier register, security risk assessments and assurance held
contracts|Procurement|Contract security clauses and supplier performance reviews, including cloud
physical|Facilities|Physical security plan, access logs, visitor records and equipment disposal records
classification|Information management|Information asset register, classification and labelling procedure
records|Information management|Privacy, records, legal obligations, retention, deletion and information transfer rules
offshore|Information management|Offshore data register and Cyber Security Unit correspondence
devsec|Projects and development|Secure development standard, code review, security testing and environment separation
projects|Projects and development|Security assessments for projects and major changes
ot|ICT operations|Operational technology inventory, risk assessment and governance record
ai|Governance|AI use register, accountable executive and risk assessments
"""

# id | who usually holds it | where to look | what good evidence looks like
HINTS = """
isms-scope|Information security manager or CISO|The ISMS manual or the ISMS committee's approved papers|States which business units, locations, systems and outsourced services are in and out of the ISMS, and is approved by an executive
policy|Information security manager|Policy library on the intranet, or the policy register held by governance|Signed or formally approved, dated, with a review date that has not passed
publish|Communications, or the intranet owner|Intranet page history, all-staff messages, or policy acknowledgement records in the learning system|Shows when staff were told and, ideally, that they acknowledged it
minutes|Executive services or board secretariat|Committee papers in the records management system|Minutes show security was discussed, decisions made and actions followed up
roles|Human resources and the information security manager|Delegations register, position descriptions, ISMS roles and responsibilities document|Named roles for the ISMS owner, risk owners and system owners, with current delegations
context|Information security manager or strategy and planning|ISMS manual, strategic plan, or a legislation and obligations register|Lists internal and external issues and interested parties, reviewed within the last year
objectives|Information security manager|ISMS plan, business plan or security strategy, and progress reports|Measurable objectives with owners and dates, and reports showing progress
resourcing|Finance and the CIO's office|Budget papers, workforce plan, security team structure|Shows security has funded positions and a budget for the year
uplift|CIO or CISO|Cyber uplift or maturity uplift plan approved by the accountable officer|Approved, with milestones and current status reported to a committee
attest|Governance, or executive services|Last year's annual return pack, audit and risk committee minutes and the published annual report|Committee endorsement, signed attestation and the submission receipt
mgmtreview|Information security manager|ISMS committee or executive meeting papers|Covers the inputs ISO 27001 lists (audit results, risks, feedback, objectives) and records decisions
audit|Internal audit or the information security manager|Internal audit plan and reports, and engagement letters for any external auditor|A programme covering the whole ISMS over a cycle, with auditors independent of what they audit
corrective|Information security manager|Corrective action register or audit findings tracker|Each finding has a root cause, an action, an owner, a due date and evidence it was closed
docreg|Information security manager or records team|Document register, or the version history in the records management system|Each ISMS document shows its owner, version, approval date and next review
metrics|Security operations or the information security manager|Monthly security dashboards or committee reports|Regular figures (for example patching, incidents, training) with actions when targets are missed
riskmethod|Risk management team|Enterprise risk management framework and the security risk procedure|Defines how likelihood and consequence are rated and who can accept which level of risk
riskreg|Risk management team and the information security manager|Risk register or GRC tool|Security risks with owners, ratings, treatments and a recent review date
soa|Information security manager|Statement of Applicability, often an appendix to the ISMS manual|Lists all 93 Annex A controls, whether each applies and why, and implementation status, signed off by risk owners
exceptions|Information security manager or architecture team|Exceptions or dispensations register|Each exception has a risk assessment, an approver at the right level and an expiry date
assurance|Information security or architecture team|Security assessment reports, penetration test reports and system assurance schedule|Assessments matched to each system's business impact level, with findings tracked to closure
systems|ICT service management or enterprise architecture|CMDB, application portfolio or system register|Each system has an owner and confidentiality, integrity and availability impact levels
assets|ICT service management|CMDB, endpoint management console, discovery or asset management tool|An inventory produced by an automated tool, recently updated, covering hardware, software and data
incidentplan|Security operations|Incident response plan and playbooks|Approved, tested in the last year, with contacts and reporting steps to the Cyber Security Unit
incidents|Security operations|Incident register in the service desk tool or security case system|Every incident logged with severity, actions, lessons learned and any notifications made
exercise|Security operations or business continuity team|Exercise plan, attendance list and post-exercise report|Held in the last 12 months, involving executives, with actions tracked
threat|Security operations|Threat intelligence subscriptions, advisory register, emails from ASD or the Cyber Security Unit|Shows advisories were received, assessed and acted on
logging|Security operations or ICT infrastructure|SIEM console, logging standard, retention settings|Lists which systems send logs, how long logs are kept and who can alter them
detection|Security operations|SIEM rule list, alert queue, triage records|Rules mapped to threats, with evidence alerts are triaged within agreed times
vulnscan|ICT infrastructure or security operations|Vulnerability scanner reports and scan schedule|Scans at the frequency the Essential Eight requires, covering all assets, with recent reports
patching|Desktop and server teams|Patch compliance dashboards in the endpoint management tool|Shows when each patch was released and when it was applied, measured against the required timeframes
unsupported|ICT infrastructure or architecture|Technology lifecycle register or asset reports filtered by end-of-support date|Every unsupported product listed with a removal date or an approved exception
baseline|ICT infrastructure|Hardening standards and configuration exports from group policy, Intune or build tools|Documented baselines plus exports or drift reports showing systems match them
appcontrol|Desktop engineering|Application control policy export and event logs|Policy covers the paths the Essential Eight lists, with logs showing blocked executions
office|Desktop engineering|Group policy or Intune configuration exports for Office and browsers|Exports showing macro, browser and application hardening settings, not only a design document
change|ICT service management|Change management procedure and change records in the service desk tool|Sample changes showing risk assessment, approval and post-implementation review
backup|ICT infrastructure|Backup console settings and schedule|Shows frequency, retention, who can access or delete backups and immutable storage
restore|ICT infrastructure or business continuity team|Restore test records and disaster recovery test reports|A recent successful restore of systems and data, with results recorded
continuity|Business continuity team|Business continuity and disaster recovery plans|Plans cover critical systems, are approved and were tested in the last year
network|Network team|Network diagrams, firewall management console, firewall rule review records|Current diagrams and a recorded periodic review of firewall rules
filtering|Messaging and security teams|Email security gateway, web proxy and endpoint protection consoles|Configuration exports showing filtering and malware protection are on and monitored
endpoint|Desktop engineering or mobility team|Endpoint and mobile device management standards and compliance reports|Compliance reports showing devices meet the standard, including remote and mobile devices
crypto|ICT security or architecture team|Encryption standard and key management procedure, configuration exports|Shows encryption in transit and at rest meets the Queensland data encryption standard
accessproc|Identity and access team or service desk|Access control standard and joiner, mover and leaver tickets|Sample tickets show approval before access and timely removal when people leave
accessreview|Identity and access team and system owners|Access review records from the identity tool or emailed sign-offs|Reviews completed for the period, including privileged accounts, with removals actioned
privileged|Identity and access team|Privileged account list from the directory or privileged access tool|Every admin account justified, separate from normal accounts, and reviewed
mfa|Identity and access team|Conditional access or MFA policy exports from the identity platform|Exports showing MFA enforced for the users and services the Essential Eight requires, and legacy sign-in blocked
secrets|Identity and access team or developers|Secrets vault, service account register, code scanning reports|Service accounts owned and reviewed, secrets stored in a vault, not in code
training|Human resources or learning and development|Learning management system completion reports|Completion rates by business area, plus the course content
hr|Human resources|Recruitment, employment contracts, code of conduct and exit checklists|Shows screening before starting, confidentiality terms and return of assets on leaving
suppliers|Procurement and contract managers|Supplier or contract register, supplier security assessments|Suppliers handling information or systems are risk-assessed, with assurance such as reports or certificates
contracts|Procurement and contract managers|Contracts and contract performance reviews|Contracts include security clauses, and reviews check suppliers meet them
physical|Facilities or property services|Physical security plan, access card logs, visitor registers, disposal certificates|Access to secure areas is restricted and logged, and equipment disposal is certified
classification|Information management or records team|Information asset register and classification procedure|Assets have owners and a classification under the QGISCF, with labelling guidance for staff
records|Information management, privacy and legal teams|Records governance policy, retention schedules, privacy policy, information transfer rules|Shows legal obligations are identified and retention and deletion follow approved schedules
offshore|Information management or information security|Offshore data register and correspondence with the Cyber Security Unit|Every offshore service holding medium or high impact information is listed with the Unit's engagement recorded
devsec|Application development or project delivery teams|Secure development standard, code review and security test records|Shows security testing before release and separate development, test and production environments
projects|Project management office or architecture team|Project security assessments, architecture review board records|Major projects have a security assessment before go-live
ot|Facilities or engineering teams|Operational technology inventory and risk assessments|OT systems listed with owners, risks assessed and governance agreed
ai|Governance, data or digital strategy team|AI use register and risk assessments|Each AI use has an accountable executive and a risk assessment
"""

CLAUSES = {
    "4.1": "context", "4.2": "context", "4.3": "isms-scope", "4.4": "isms-scope docreg",
    "5.1": "minutes resourcing", "5.2": "policy publish", "5.3": "roles",
    "6.1.1": "riskreg corrective", "6.1.2": "riskmethod", "6.1.3": "soa", "6.2": "objectives",
    "6.3": "change minutes", "7.1": "resourcing", "7.2": "training roles", "7.3": "training publish",
    "7.4": "publish", "7.5.1": "docreg", "7.5.2": "docreg", "7.5.3": "docreg",
    "8.1": "uplift contracts", "8.2": "riskreg", "8.3": "soa", "9.1": "metrics", "9.2.1": "audit",
    "9.2.2": "audit", "9.3.1": "mgmtreview", "9.3.2": "mgmtreview", "9.3.3": "mgmtreview",
    "10.1": "corrective metrics", "10.2": "corrective",
}

IS18 = {
    "1.1": "isms-scope policy soa", "2.1": "riskmethod riskreg", "2.2": "riskreg minutes",
    "2.3": "ot", "3.1": "uplift riskmethod", "4.1": "systems assurance", "4.2": "exercise",
    "5.1": "attest minutes", "5.2": "attest", "5.3": "attest", "5.4": "uplift attest",
    "R.1": "attest", "R.2": "incidents", "R.3": "offshore", "R.4": "systems",
}

# Annex A: control | evidence | minimum level (D=Designed, I=Implemented, O=Operating) | question
ANNEX = """
5.1|policy publish|I|Are security policies approved, published, acknowledged and reviewed?
5.2|roles|I|Is every security responsibility assigned to someone?
5.3|roles accessreview|O|Are conflicting duties separated, or compensated for where they cannot be?
5.4|minutes publish|I|Do managers require staff to follow security policy?
5.5|incidentplan roles|I|Is it known who contacts which authority, and when?
5.6|threat|I|Is the department connected to security forums and advisory sources?
5.7|threat|O|Is threat information analysed and acted on?
5.8|projects|O|Do projects assess and treat security risk before go-live?
5.9|assets classification|O|Is there a current inventory of information and assets with owners?
5.10|policy publish|I|Are acceptable use rules defined and accepted?
5.11|hr assets|O|Are assets returned when people leave or change role?
5.12|classification|I|Is information classified under the QGISCF?
5.13|classification|I|Is classified information labelled?
5.14|records|I|Are rules for transferring information defined and followed?
5.15|accessproc|I|Are access rules based on business and security need?
5.16|accessproc|O|Are identities managed from creation to removal?
5.17|mfa secrets|I|Are passwords and other credentials issued and managed securely?
5.18|accessproc accessreview|O|Are access rights granted, reviewed and removed on time?
5.19|suppliers|I|Are supplier security risks identified and managed?
5.20|contracts|I|Do supplier agreements carry security obligations?
5.21|suppliers|I|Are ICT supply chain risks addressed?
5.22|contracts|O|Are supplier services monitored and their changes managed?
5.23|contracts suppliers|I|Are cloud services acquired, used and exited under security rules?
5.24|incidentplan roles|I|Is incident management planned, with roles assigned?
5.25|incidents detection|O|Are security events assessed and classified consistently?
5.26|incidents|O|Are incidents handled according to the procedure?
5.27|incidents corrective|O|Do incidents lead to improvements?
5.28|incidentplan|D|Is there a procedure for preserving evidence?
5.29|continuity|I|Is security maintained during disruption?
5.30|continuity restore|O|Is ICT recovery planned and tested against business needs?
5.31|records context|I|Are legal, regulatory and contractual obligations identified and met?
5.32|records|I|Are intellectual property and licence obligations managed?
5.33|records|I|Are records protected for their retention period?
5.34|records|I|Are privacy obligations for personal information met?
5.35|audit assurance|O|Is security reviewed independently at planned intervals?
5.36|audit metrics|O|Do managers check compliance with security rules?
5.37|docreg|I|Are operating procedures documented and available?
6.1|hr|O|Are people screened in proportion to their access?
6.2|hr|I|Do employment terms state security responsibilities?
6.3|training|O|Do staff receive current security training?
6.4|hr|D|Is there a disciplinary process for security breaches?
6.5|hr accessproc|O|Are duties that continue after exit communicated and enforced?
6.6|hr contracts|I|Are confidentiality agreements in place and reviewed?
6.7|endpoint policy|I|Is remote work secured?
6.8|incidentplan training|I|Can staff report security events easily, and do they?
7.1|physical|I|Are secure areas bounded and protected?
7.2|physical|O|Is entry controlled and recorded?
7.3|physical|I|Are offices, rooms and facilities secured?
7.4|physical|O|Are premises monitored for unauthorised access?
7.5|physical continuity|I|Are physical and environmental threats addressed?
7.6|physical|I|Are there rules for working in secure areas?
7.7|physical policy|I|Are clear desk and clear screen rules applied?
7.8|physical|I|Is equipment sited and protected?
7.9|endpoint physical|I|Are assets protected off site?
7.10|endpoint physical|I|Is storage media managed from acquisition to disposal?
7.11|physical continuity|I|Are power and other utilities protected against failure?
7.12|physical network|I|Is cabling protected?
7.13|physical|I|Is equipment maintained?
7.14|physical|O|Is data removed before equipment is disposed of or reused?
8.1|endpoint|I|Are user devices managed and protected?
8.2|privileged accessreview|O|Are privileged rights restricted and reviewed?
8.3|accessproc|I|Is access to information restricted by the access rules?
8.4|devsec|I|Is access to source code controlled?
8.5|mfa|I|Is authentication strong enough for what it protects?
8.6|continuity metrics|I|Is capacity monitored and planned?
8.7|filtering|O|Is malware protection in place and kept current?
8.8|vulnscan patching|O|Are technical vulnerabilities found and fixed on time?
8.9|baseline|O|Are configurations defined, applied and monitored?
8.10|records|I|Is information deleted when no longer needed?
8.11|records devsec|I|Is sensitive data masked where required?
8.12|filtering|I|Are data leakage controls applied to sensitive information?
8.13|backup restore|O|Are backups taken and restores tested?
8.14|continuity|I|Is there enough redundancy for availability needs?
8.15|logging|O|Are logs produced, protected and reviewed?
8.16|detection|O|Are systems monitored for unusual activity?
8.17|logging|I|Are system clocks synchronised?
8.18|privileged appcontrol|I|Is use of powerful utility programs restricted?
8.19|appcontrol change|O|Is software installation on production systems controlled?
8.20|network|I|Are networks secured and managed?
8.21|network contracts|I|Are network service security requirements defined and met?
8.22|network|I|Are networks segregated?
8.23|filtering|I|Is access to malicious websites filtered?
8.24|crypto|I|Are cryptography and keys managed by defined rules?
8.25|devsec|I|Are security rules applied across the development lifecycle?
8.26|devsec projects|I|Are security requirements set for applications?
8.27|devsec|D|Are secure engineering principles defined and used?
8.28|devsec|I|Is secure coding practised?
8.29|devsec|O|Is security tested before acceptance?
8.30|devsec contracts|I|Is outsourced development overseen?
8.31|devsec|I|Are development, test and production separated?
8.32|change|O|Are changes controlled?
8.33|devsec records|I|Is test data protected?
8.34|audit|D|Is audit testing of live systems planned to avoid disruption?
"""

E8 = {
    "Patch applications": "assets vulnscan patching unsupported",
    "Patch operating systems": "assets vulnscan patching unsupported",
    "Multi-factor authentication": "mfa logging incidentplan incidents",
    "Restrict administrative privileges": "privileged accessreview secrets logging",
    "Application control": "appcontrol logging",
    "Restrict Microsoft Office macros": "office",
    "User application hardening": "office baseline logging",
    "Regular backups": "backup restore",
}

# ASD Essentials for enterprise IT (published 15 October 2026), transcribed from cyber.gov.au.
# Domains: B boundary, I identity, C critical processes, P privileged, S business systems, U user devices.
# G = governance and culture, V = visibility and response (capability domains).
ASD = """
GOV-01|G|Formally define and establish executive and board-level accountabilities for cyber security, including setting, monitoring and adjusting organisational risk appetite, and review these accountabilities at a defined cadence.
GOV-08|G|Establish and maintain executive accountability for the use, governance and risk management of artificial intelligence within the organisation.
GOV-04|G|Assign sufficient cyber security personnel and resources with the required skills to operate, monitor, maintain and manage the lifecycle of security controls and define cyber security responsibilities within role descriptions.
GOV-04|G|Periodically review cyber security resourcing against cyber threat trends, cyber security incident outcomes and organisational changes.
GOV-03|G|Establish and maintain a risk management methodology and plan that is used to assess and treat cyber security risks.
GOV-11|G|Select and engage suppliers of software, hardware and services on the basis of a cyber supply chain risk assessment proportionate to the risk the supplier introduces, and retain appropriate assurance evidence to support the decision.
GOV-11|G|Maintain current assurance that suppliers continue to meet their cyber security commitments, and act when that assurance lapses or the supplier's risk changes.
GOV-14|G|Establish and maintain a process for identifying, assessing and treating cyber security risks associated with legacy systems and unsupported technologies through compensating controls, enhanced monitoring and assurance until the systems can be removed or replaced.
PRO-14|G|Update and provide cyber security awareness training on a regular basis to reflect current threats and operational considerations.
IDE-01|V|Use an approved asset inventory mechanism that supports automated discovery to detect new and changed physical and non-physical assets.
IDE-04|V|Identify relevant weaknesses, malicious actor techniques and cyber threat behaviours when undertaking risk assessments and review these inputs on a continuous basis.
PRO-13|V|Identify unsecured keys, secrets and credentials by regularly scanning codebases, configuration files, file shares and user collaboration platforms.
DET-01|V|Establish a centralised event log storage capability that protects logs from unauthorised access or modification.
DET-02|V|Ensure detection logic identifies unauthorised changes, anomalous authentication activity and suspicious software execution.
DET-03|V|Triage alerts and events in a timely manner to determine whether cyber security incident thresholds have been met.
DET-03|V|Use indicators from across identities, applications, data and infrastructure activity rather than isolated signals when identifying cyber security incidents.
DET-05|V|Review detection coverage periodically to identify gaps arising from new assets, services or architectural changes.
RES-05|V|Integrate external coordination obligations into cyber security incident response activities where required.
RES-03|V|Use documented, tested and approved cyber security incident response procedures when responding to cyber security incidents.
RES-04|V|Perform post-cyber security incident reviews to identify the security gaps that enabled each stage of the cyber security incident.
RES-04|V|Evaluate the monitoring coverage and cyber security incident response procedures following cyber security incidents.
IDE-01|BICPSU|Maintain current records of assets including infrastructure, operating systems, applications, identities, credentials and data.
PRO-01|BICPSU|Design systems securely to provide visibility, enforce authorised access, protect data, minimise required and default privileges, limit exposed services and remove unnecessary functionality.
PRO-01|BICPSU|Secure build and deployment processes to enforce controls consistently across systems.
PRO-16|BICPSU|Assess the integrity and authenticity of software, components and updates before use, and verify provenance where suitable supplier evidence is available.
PRO-16|BICP|Use vendor advisories and threat intelligence to maintain awareness of supplier, product and component exposure to compromise, and act within timeframes proportionate to the risk.
PRO-13|BICPSU|Identify and disable or remove default and unused accounts regularly, permitting exceptions only where the account is documented, justified, hardened and monitored.
PRO-13|BICPS|Store authentication keys, secrets and tokens in approved secure repositories with access controls, including MFA.
PRO-13|BICPSU|Use phishing-resistant MFA for users authenticating to systems, including from untrusted, external or high-risk locations.
PRO-13|BICPSU|Disable legacy authentication protocols or, where this is not feasible, restrict and monitor their use, apply compensating controls and establish a time-bound decommissioning plan.
PRO-13|BICPSU|Ensure that user, machine, system and service account credentials are unique per system or account, particularly in high-privilege contexts.
PRO-12|BICPSU|Periodically review and update access privileges in alignment with current roles, duties and business requirements.
PRO-12|BICP|Grant only authorised administrative roles permissions to create, modify or delete accounts and roles, and access privileged functions or applications.
PRO-12|BICP|Provision user, administrative and non-person accounts with only the minimum access and privileges required to perform defined operational functions.
PRO-05|BICP|Ensure administrative activities can only be performed from dedicated and hardened environments that are isolated from unprivileged user workloads.
PRO-05|BICP|Enforce explicit session establishment controls before privileged actions are permitted, including the use of time-bound privilege grants.
PRO-05|BICP|Record all administrative or management actions that modify systems, configurations or controls, including the details of the associated user, timestamp and target.
PRO-04|BICPSU|Define approved configuration baselines, informed by vendor and industry hardening guidance, that disable or remove unnecessary services, insecure settings, and unsupported or weak communication protocols.
PRO-04|BICPSU|Deploy approved configuration baselines on systems, including infrastructure, operating systems and applications.
PRO-04|BICPSU|Detect and respond to configuration drift using scheduled technical assessments and, where supported, automated monitoring, based on system criticality and change rate.
PRO-06|BICPSU|Identify known software and configuration weaknesses of assets through continuous and repeatable assessment activities, including vulnerability scanning activities.
PRO-06|BICPSU|Apply security patches or updates within defined risk-based timeframes or automatically where operational impact is low.
PRO-06|BICPSU|Remediate or mitigate vulnerabilities exceeding defined risk thresholds within defined timeframes based on exploitation, exposure, criticality, impact and compensating controls, and verify treatment effectiveness.
PRO-07|BICPSU|Permit only supported, verified and organisation-authorised software to execute on systems, with exceptions minimised, formally risk accepted, time-bound, monitored and regularly reviewed.
PRO-07|BICPSU|Restrict administrative and management tooling to approved software sets and executed from only authorised, known locations.
PRO-10|BICPS|Back up important data, applications and settings on a defined schedule to secure, resilient storage protected by encryption and immutable, offline, logically isolated or equivalent controls.
PRO-10|BICPS|Isolate backup repositories from general user environments and production workloads, ensuring they are separated from primary systems to prevent unauthorised access, modification or deletion.
PRO-10|BICPS|Conduct regular testing of backup and restoration procedures to ensure that backups are reliable and capable of meeting defined recovery time objectives and recovery point objectives.
PRO-18|BICPS|Isolate systems within network zones based on business criticality and trust level, and restrict and monitor inbound and outbound access to explicitly approved pathways and services.
PRO-18|BICPS|Limit lateral movement between, and within, network segments to explicitly approved pathways and services, based on business requirements and trust levels.
PRO-09|BICPS|Inspect outbound content flows to detect unauthorised transfer of sensitive or high-value data.
PRO-09|BC|Block outbound network connections to known malicious or untrusted destinations.
PRO-09|BC|Inspect inbound content from external or untrusted sources to prevent delivery of malicious or unsafe content.
PRO-14|BICP|Ensure all personnel receive cyber security awareness training, that is tailored to how they will interact with systems, applications and data in their assigned roles, before being granted access to organisational systems and data.
DET-01|BICPSU|Protect event logs from unauthorised access, modification or deletion, including by encrypting them during transit and at rest and securing the systems and accounts used to store, manage and analyse them.
DET-01|BICPSU|Forward high-value, security-relevant event logs and configuration changes from infrastructure, operating systems and applications to a central log storage capability.
DET-04|BICP|Continuously monitor and analyse software execution behaviour on systems to detect where legitimate tools and utilities are being used for malicious purposes.
DET-02|BICPSU|Ensure event logs are normalised, time-synchronised and enriched to support correlation across systems and environments.
"""

ASD_EVIDENCE = {
    "GOV-01": "roles minutes", "GOV-08": "ai roles", "GOV-04": "resourcing roles",
    "GOV-03": "riskmethod riskreg", "GOV-11": "suppliers contracts", "GOV-14": "unsupported riskreg",
    "PRO-14": "training", "IDE-01": "assets", "IDE-04": "threat riskreg", "PRO-13": "mfa secrets accessproc",
    "DET-01": "logging", "DET-02": "detection logging", "DET-03": "detection incidents",
    "DET-04": "detection appcontrol", "DET-05": "detection", "RES-03": "incidentplan exercise",
    "RES-04": "incidents corrective", "RES-05": "incidentplan incidents", "PRO-01": "devsec projects baseline",
    "PRO-16": "suppliers threat", "PRO-12": "accessreview privileged", "PRO-05": "privileged logging",
    "PRO-04": "baseline", "PRO-06": "vulnscan patching", "PRO-07": "appcontrol unsupported",
    "PRO-10": "backup restore", "PRO-18": "network", "PRO-09": "filtering",
}


def rows(text):
    return [line.split("|") for line in text.strip().splitlines()]


def load(name):
    return json.loads((LIB / f"{name}.json").read_text(encoding="utf-8"))


def save(name, data):
    (LIB / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def main():
    hints = {i: {"owner": o, "where": w, "good": g} for i, o, w, g in rows(HINTS)}
    evidence = [{"id": i, "area": a, "title": t, **hints[i]} for i, a, t in rows(EVIDENCE)]
    known = {e["id"] for e in evidence}
    assert set(hints) == known, f"hints and evidence differ: {set(hints) ^ known}"

    def link(spec):
        ids = spec.split()
        assert set(ids) <= known, f"unknown evidence id in {spec!r}"
        return ids

    save("evidence", {"libraryVersion": "0.1-draft", "items": evidence})

    for name, mapping, key in (("iso27001-clauses", CLAUSES, lambda c: c["reference"]),
                               ("is18", IS18, lambda c: c["id"][5:])):
        data = load(name)
        for criterion in data["criteria"]:
            criterion["evidence"] = link(mapping[key(criterion)])
        save(name, data)

    levels = {"D": "Designed", "I": "Implemented", "O": "Operating effectively"}
    annex = {f"A.{r}": (e, l, q) for r, e, l, q in rows(ANNEX)}
    data = load("iso27001-annex-a")
    assert set(annex) == {c["reference"] for c in data["criteria"]}, "Annex A rows do not match the template"
    for criterion in data["criteria"]:
        spec, level, question = annex[criterion["reference"]]
        criterion.update(question=question, minimumLevel=levels[level], evidence=link(spec))
    data["source"] = data["source"].split(";")[0] + "; questions are original"
    save("iso27001-annex-a", data)

    data = load("essential-eight")
    for criterion in data["criteria"]:
        criterion["evidence"] = link(E8[criterion["strategy"]])
    save("essential-eight", data)

    names = {"B": "Boundary services", "I": "Identity services", "C": "Critical processes and services",
             "P": "Privileged environments", "S": "Business systems", "U": "User devices",
             "G": "Governance and culture", "V": "Visibility and response"}
    actions = [{"id": f"ASD-{n:02d}", "principle": p, "domains": [names[d] for d in domains],
                "action": action, "evidence": link(ASD_EVIDENCE[p])}
               for n, (p, domains, action) in enumerate(rows(ASD), 1)]
    save("asd-essentials", {
        "libraryVersion": "0.1-draft",
        "source": "ASD Essentials for enterprise IT, published 15 October 2026, "
                  "https://www.cyber.gov.au/essentials/publication/essentials-for-enterprise-it "
                  "(Australian Signals Directorate)",
        "criteria": actions})
    print(len(evidence), "evidence requests;", len(actions), "ASD actions;", len(annex), "Annex A controls")


if __name__ == "__main__":
    main()
