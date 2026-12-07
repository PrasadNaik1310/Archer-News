#!/usr/bin/env python3
"""Generate a deterministic, fully synthetic, keyless clustering corpus."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"

# Each narrative contains four separate developments. Four reports per
# development produce 160 articles, with labels written to another file.
STORIES = [
    ("s01", "Northstar Civic Works", "Northstar governance review", "Northstar Civic Works is a fictional bridge and public-works operator.", [
        ("audit", "orders an independent audit of three bridge tenders", "Auditor Elias Rook will inspect bid scoring and vendor contacts; new discretionary awards are paused.", "The audit follows a board committee's discovery of missing approval records."),
        ("interim", "publishes an interim review finding inconsistent change-order records", "The review cannot reconstruct two cost approvals but finds no evidence sufficient to establish favoritism.", "The East Reach and Bellwater contracts remain active during the document review."),
        ("directors", "appoints Anika Sorell and Tomas Vale as independent directors", "The pair will lead a procurement panel and publish quarterly reviews of tender exceptions.", "Shareholders approved the appointments after the interim audit was circulated."),
        ("reforms", "adopts a public tender register and mandatory conflict checks", "Large contract variations now require board review; an external monitor will report twice in a year.", "The Meridian Infrastructure Commission has closed its initial document request.")
    ]),
    ("s02", "Lydian Harbor Bank", "Lydian Harbor Bank capital restructuring", "Lydian Harbor Bank is a fictional regional lender balancing refinancing and deposit costs.", [
        ("results", "reports a narrower margin and begins a capital review", "Finance chief Petra Noll will assess maturities, business deposits and planned technology spending.", "The bank says credit quality remained stable despite higher deposit costs."),
        ("notes", "offers holders an exchange into longer-dated subordinated notes", "The proposal extends maturities and revises the coupon, subject to holder participation and clearance.", "The offer is part of a balance-sheet review rather than a new lending push."),
        ("investment", "secures preferred-share investment from the Meridian Civic Fund", "The fictional fund will provide new qualifying capital in exchange for fixed dividends and limited votes.", "The investment follows the note exchange and liquidity review."),
        ("portfolio", "sells its legacy equipment-finance portfolio to Calder Union", "The transfer releases servicing capacity and capital for the bank's regional commercial book.", "Borrower notices and supervisory sign-off remain conditions to closing.")
    ]),
    ("s03", "Asterion Labs", "Asterion Labs expands its Orion developer platform", "Asterion Labs is a fictional artificial-intelligence software company.", [
        ("model", "releases Orion, a model for structured document research", "The preview extracts tables and compares long filings; a small evaluation group will test reliability.", "Asterion says cited research notes are a central design goal."),
        ("api", "opens a versioned Orion API to independent software teams", "The preview adds key rotation, request logs and project-level usage dashboards.", "Customer prompt retention is disabled by default while integration feedback is collected."),
        ("cloud", "selects Cloudmere to host Orion in two additional regions", "The capacity agreement is intended to reduce response delays for teams serving distant users.", "Asterion says Cloudmere cannot access training data and customer projects remain isolated."),
        ("pricing", "replaces per-seat preview fees with usage-based tiers", "New plans meter processed input and generated output, with a monthly transition allowance.", "Small teams said uneven workloads made fixed seats difficult to budget.")
    ]),
    ("s04", "Veyra and Ordan", "Veyra and Ordan's Selwick trade corridor dispute", "Veyra and Ordan are fictional neighboring countries negotiating trade controls.", [
        ("controls", "Veyra introduces licenses for selected machinery exports to Ordan", "Food and medicine are exempt, while customs officials request new end-user certificates.", "Ordan's trade ministry calls the change unilateral and summons Veyra's envoy."),
        ("talks", "restart trade negotiations in the neutral city of Darsen", "Delegates will discuss customs data, disputed shipments and a verification process.", "Neither government agrees to suspend existing controls before the meeting."),
        ("protocol", "sign a temporary shared-manifest and priority-cargo protocol", "A joint desk can clear food, medical supplies and factory parts within one business day.", "The 90-day arrangement leaves export licensing in force."),
        ("corridor", "restore scheduled commercial traffic through the Selwick corridor", "Customs teams clear a backlog and begin weekly throughput reviews.", "The governments schedule another negotiation round while the wider dispute remains unresolved.")
    ]),
    ("s05", "Bluehaven Energy", "Bluehaven Energy's Tern Shoal wind project", "Bluehaven Energy is a fictional offshore renewable-power developer.", [
        ("permit", "wins coastal approval for its 42-turbine Tern Shoal project", "Seasonal construction limits and a protected fishing route are attached to the permit.", "The Coast of Elms authority completed a marine and navigation review."),
        ("finance", "closes a bond and development-loan package for construction", "Funds cover foundations, East Quay upgrades and the subsea export cable.", "Later draws depend on engineering milestones and habitat reports; the Meridian Civic Fund joins lenders."),
        ("turbines", "awards Vela Marine Systems the turbine supply contract", "Vela will supply 42 machines, train local technicians and maintain a parts depot.", "Factory slots are reserved after final seabed surveys."),
        ("storage", "partners with Storvale on a battery beside its onshore substation", "The 300-megawatt-hour system is designed to smooth short output swings, not raise permitted generation.", "Equipment orders are aligned with a revised cable connection schedule.")
    ]),
    ("s06", "Norvale Therapeutics", "Norvale's fictional NQ-17 research programme", "Norvale Therapeutics is a fictional biotechnology company; NQ-17 is an invented research compound.", [
        ("preclinical", "reports a laboratory signal in a preclinical NQ-17 cell study", "The company will repeat assays at two independent laboratories before drafting a protocol.", "The work is early research and establishes neither human safety nor effectiveness."),
        ("sites", "adds three academic centers to plan a possible first-in-human study", "Site teams will advise on sample handling and protocol feasibility; no participants are enrolled.", "Any study would require separate review and authorization."),
        ("review", "submits a briefing package to the fictional Medicines Research Office", "Reviewers request additional stability data before a formal application can be filed.", "Acceptance permits scientific discussion only and is not trial authorization."),
        ("manufacturing", "starts a non-clinical engineering run for small-batch material", "Analysts will check consistency and share a quality summary with reviewers.", "The run is research preparation, not commercial production or patient treatment.")
    ]),
    ("s07", "Morrow and Pine", "Morrow & Pine's retail and refill strategy", "Morrow & Pine is a fictional home-and-personal-care retailer.", [
        ("refill", "begins a refill-packaging pilot in 24 stores", "Six household products are offered through cleaned reusable containers at lower prices.", "The retailer tracks returns, hygiene checks and waste before deciding on expansion."),
        ("membership", "replaces points with a shared household membership", "Accounts gain shared shopping lists, pickup windows and refill credits.", "Existing points remain valid during the transition; members can control purchase visibility."),
        ("suppliers", "signs four regional suppliers after winter delivery disruptions", "Local contracts cover shelf-stable food and cleaning ingredients.", "The arrangement shortens some routes but may leave store assortments less uniform."),
        ("stores", "plans 18 compact outlets near transit hubs", "The format combines pickup lockers, refill counters and daily essentials.", "Lease reviews are underway and current stores are not included in the plan for closure.")
    ]),
    ("s08", "LumenArc Media", "LumenArc Media's streaming and creator expansion", "LumenArc Media is a fictional entertainment distributor and production company.", [
        ("license", "licenses the Northline documentary archive for three years", "The catalog adds 140 restored programs with subtitle rights in four languages.", "The contract excludes theatrical distribution while audio restoration is completed."),
        ("studio", "agrees with Pineglass Studios to co-produce four limited series", "Pineglass leads production and LumenArc distributes through existing channels.", "Scripts are commissioned before budgets and release dates are announced."),
        ("platform", "launches Orbit, a subscription video service in its home market", "The first release combines licensed archive titles and new Pineglass productions.", "Offline viewing and family profiles are planned after the initial device rollout."),
        ("creators", "funds a first cohort of twelve independent documentary makers", "Participants keep underlying rights and grant a limited first-window license.", "The fixed-budget program includes editing support but no promise of future commissions.")
    ]),
    ("s09", "Caldera Rail", "Caldera Rail's passenger and electrification overhaul", "Caldera Rail is a fictional passenger railway serving the Meridian region.", [
        ("fares", "introduces capped monthly fares after a commuter trial", "The new pass limits repeat charges while preserving discounts for off-peak travel.", "Rider groups asked for simpler transfers across the Meridian region."),
        ("fleet", "orders battery-electric trains for the unelectrified eastern branch", "The first 18 units are scheduled for delivery after depot charging works.", "The route currently relies on diesel trains and has no continuous overhead wires."),
        ("works", "begins rebuilding the East Quay interchange and accessible platforms", "Temporary boarding areas and revised bus connections will stay in place through autumn.", "The project follows a safety review of crowding during peak departures."),
        ("funding", "wins a public infrastructure grant for signaling and station upgrades", "The grant covers digital signaling, lifts and track drainage across four towns.", "Caldera Rail must publish quarterly cost and delivery reports to the transport authority.")
    ]),
    ("s10", "EmberVale Foods", "EmberVale Foods' cold-chain modernization", "EmberVale Foods is a fictional regional producer and distributor of chilled goods.", [
        ("recall", "recalls one chilled soup batch after a packaging seal fault", "Retailers remove the dated lot while the company inspects its filling line.", "No illness reports are confirmed; customers are offered a refund through stores."),
        ("audit", "publishes an independent review of its chilled-food handling controls", "The audit recommends faster temperature alerts and clearer shift handovers.", "EmberVale says the review concerns process design, not a confirmed contamination event."),
        ("warehouse", "opens a temperature-monitored distribution hub outside Bellwater", "The facility adds route sensors and backup refrigeration for regional deliveries.", "Local growers expect shorter delivery windows during the summer harvest."),
        ("traceability", "rolls out batch tracking from farm gate to retail shipment", "Participating suppliers scan lot codes at packing, dispatch and receiving points.", "The system follows the recall review and will be expanded in stages.")
    ])
]

REPORT_STYLES = [
    ("company", "{actor} said today it {action}. {detail} {context}"),
    ("local", "The development affects {affected}. {actor} {action}, and {detail} {context}"),
    ("records", "A notice issued this week says {actor} {action}. It specifies that {detail} {context}"),
    ("analyst", "For {affected}, the immediate change is clear: {actor} {action}. {detail} {context}"),
]


def make_text(org, event, index, story_context):
    event_name, action, detail, context = event
    affected = [
        story_context.split(".")[0],
        f"suppliers and customers linked to {org}",
        f"projects being followed by local officials",
        f"investors and operating teams at {org}",
    ][index]
    template = REPORT_STYLES[index]
    text = template[1].format(
        actor=org, action=action, detail=detail, context=context, affected=affected
    )
    if index == 0:
        text += f" {org} said the {event_name} step will be reviewed again in the next reporting period."
    elif index == 1:
        text += f" The update is one stage in the broader {story_context.split('.')[0].lower()}."
    elif index == 2:
        text += f" The filing gives no additional timetable beyond the next scheduled review."
    else:
        text += f" No final assessment has been issued on the wider program."
    return text


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    articles, labels, queries, query_labels = [], {}, [], {}
    base = date(2025, 1, 7)
    for si, (story_id, org, story_title, context, events) in enumerate(STORIES):
        for ei, event in enumerate(events):
            event_id = f"{story_id}-e{ei + 1:02d}"
            first_id = None
            for ri in range(4):
                article_id = f"a{len(articles) + 1:03d}"
                first_id = first_id or article_id
                pub_date = base + timedelta(days=si * 19 + ei * 31 + ri * 3)
                articles.append({
                    "article_id": article_id,
                    "title": f"{org}: {event[0].replace('-', ' ').title()} update {ri + 1}",
                    "text": make_text(org, event, ri, context),
                    "publisher": f"Archer Evaluation Desk {ri + 1} (Synthetic)",
                    "published_at": pub_date.isoformat(),
                })
                labels[article_id] = {"story_id": story_id, "event_id": event_id}
            query_id = f"q-{event_id}"
            queries.append({
                "query_id": query_id,
                "text": f"{org} {event[0].replace('-', ' ')} {event[1]} {event[2]}",
                "kind": "same_event",
                "source_article_id": first_id,
            })
            query_labels[query_id] = {"story_id": story_id, "event_id": event_id}
        story_query_id = f"q-{story_id}-story"
        queries.append({
            "query_id": story_query_id,
            "text": f"{story_title} recent developments and timeline",
            "kind": "same_story",
            "source_article_id": None,
        })
        query_labels[story_query_id] = {"story_id": story_id, "event_id": None}

    (DATA / "article_payloads.json").write_text(
        json.dumps({"articles": articles}, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / "ground_truth_labels.json").write_text(
        json.dumps({"labels": labels}, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / "retrieval_queries.json").write_text(
        json.dumps({"queries": queries}, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / "retrieval_labels.json").write_text(
        json.dumps({"labels": query_labels}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Generated {len(articles)} articles, {len(labels)} labels, {len(queries)} queries.")


if __name__ == "__main__":
    main()
