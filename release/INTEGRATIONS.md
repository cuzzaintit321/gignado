# Marketplace integration release gates

## Prolific
Official participant guidance: https://participant-help.prolific.com/en/articles/445023-how-will-i-know-when-there-are-new-studies
Official reservation automation policy: https://participant-help.prolific.com/en/articles/726488-429-too-many-requests-errors
Do not ship direct participant polling or automatic reservation. Researcher API is not a participant opportunity feed. Investigate user-authorized invitation email processing instead; invitations are not exhaustive.

## Respondent
https://www.respondent.io/research-projects
Participant invitations include topic, time and pay. Investigate opt-in email processing; direct automated access has not been approved.

## Other providers
UserTesting, User Interviews and CloudResearch Connect: permission and supported interfaces not yet verified. Do not advertise live integration.

## Launch gate
At least one real authorized source must pass end-to-end discovery, deduplication, payout filtering and notification testing. Do not enable paid subscriptions until this gate passes. Email ingestion requires explicit user authorization, minimal scopes, retention controls and provider-specific invitation parsing. No automatic applications or reservations without explicit provider permission.
