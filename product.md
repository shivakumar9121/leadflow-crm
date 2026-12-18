# Product brief | A first response for every enquiry

## Problem and users

A small services team loses prospects when Instagram and website enquiries sit in separate inboxes. A sales coordinator needs a single contact history. A consultant needs a scoped project and a proposed meeting time. A prospect needs a relevant first response and a reliable way to stop contact.

## First release

An enquiry creates or updates a contact, records which channel delivered the event and saves the available project facts. Each lead gets a priority, a confidence index and a plain-language explanation. Sales can inspect messages and status history in the inbox. The simulator records what would be sent so reviewers can test it without contacting anyone.

A buyer with a funded, urgent request receives a request for meeting preferences. Once they reply, the consultant checks the calendar and confirms the slot manually. A prospect who supplies only a service gets one or two questions. A clear non-buyer receives no outreach. Silence produces no further messages.

## Where sales takes over

A request for a person, complaint, abuse, possible manipulation, ambiguous identity, missing contact or uncertain decision goes to the sales queue. The coordinator filters the dashboard to handovers, checks source records and takes ownership outside the simulator. The reviewer should record whether the escalation was useful, correct any facts and decide whether a response is permitted. The current demo stops at assignment. Opt-out blocks all outbound automation, even after a later enquiry.

## Pilot acceptance criteria

Measure on consented, independently labelled examples before rollout. Targets below are proposed gates.

- Identify at least 95% of sales-confirmed Hot leads. Track precision alongside recall so sales can estimate the extra review burden.
- Keep the 95th percentile from receipt to first eligible outbox entry under 60 seconds. Report failed deliveries separately.
- Have a coordinator accept at least 90% of assigned handovers within one business hour. Record assignment and acknowledgement timestamps in the pilot.
- Allow zero post-opt-out sends and zero duplicate deliveries on webhook retries. Any violation pauses automated delivery.

## Risks and rollout

Pilot in shadow mode. Review false Cold cases daily and sample accepted Hot cases weekly. A shared phone may represent multiple people, and a mistyped email can misdirect replies. Verify contact ownership before real outreach. Add role-based access, retention controls and provider-side delivery receipts before connecting external accounts. Replace the single SQLite writer with queued workers when model latency starts delaying unrelated leads.
