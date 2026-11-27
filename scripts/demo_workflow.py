"""Demonstrate the complete synthetic authorization workflow."""

import subprocess
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

BASE_URL = "http://127.0.0.1:8015"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)

    print(f"PASS: {message}", flush=True)


def get_token(user_id):
    return subprocess.check_output(
        [
            "docker",
            "compose",
            "--profile",
            "api",
            "exec",
            "-T",
            "api",
            "python",
            "-m",
            "scripts.issue_token",
            user_id,
        ],
        text=True,
    ).strip()


def call(
    client,
    method,
    path,
    expected_status=200,
    token=None,
    body=None,
):
    headers = {}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    response = client.request(
        method,
        path,
        headers=headers,
        json=body,
    )

    if response.status_code != expected_status:
        correlation_id = response.headers.get(
            "X-Request-ID",
            "unavailable",
        )

        raise RuntimeError(
            f"{method} {path}: expected {expected_status}, "
            f"received {response.status_code}. "
            f"Request ID: {correlation_id}"
        )

    return response.json()


def main():
    print("\nPRIOR AUTHORIZATION API")
    print("Synthetic end-to-end demonstration")
    print("=" * 55)

    service_date = datetime.now(ZoneInfo("Pacific/Honolulu")).date() + timedelta(days=7)

    if not date(2025, 1, 1) <= service_date <= date(2028, 12, 31):
        raise RuntimeError("Demo service date is outside seeded coverage.")

    with httpx.Client(
        base_url=BASE_URL,
        timeout=15,
    ) as client:
        # Health checks

        live = call(
            client,
            "GET",
            "/health/live",
        )

        check(
            live == {"status": "ok"},
            "Application liveness",
        )

        ready = call(
            client,
            "GET",
            "/health/ready",
        )

        check(
            ready == {"status": "ready"},
            "Database readiness",
        )

        call(
            client,
            "GET",
            "/v1/me",
            expected_status=401,
        )

        check(
            True,
            "Unauthenticated access rejected",
        )

        # Synthetic identities

        provider = get_token("provider-hawaii")
        reviewer_one = get_token("reviewer-001")
        reviewer_two = get_token("reviewer-002")
        admin = get_token("admin-001")
        member = get_token("member-002")
        other_member = get_token("member-001")
        other_provider = get_token("provider-east")

        identity = call(
            client,
            "GET",
            "/v1/me",
            token=provider,
        )

        check(
            identity["user_id"] == "provider-hawaii" and identity["role"] == "provider",
            "Provider identity authenticated",
        )

        # Provider submission

        submitted = call(
            client,
            "POST",
            "/v1/provider/requests",
            expected_status=201,
            token=provider,
            body={
                "member_id": 2,
                "diagnosis_code": "M25.561",
                "service_date": service_date.isoformat(),
                "clinical_note": "Synthetic demonstration note",
                "procedures": [
                    {
                        "code_system": "CPT",
                        "procedure_code": "97110",
                        "units": 6,
                    },
                    {
                        "code_system": "HCPCS",
                        "procedure_code": "E0114",
                        "units": 1,
                    },
                ],
            },
        )

        request_id = submitted["id"]
        procedures = submitted["procedures"]

        print(f"\nAuthorization ID: {request_id}\n")

        check(
            submitted["status"] == "pending" and len(procedures) == 2,
            "Provider submitted two procedures",
        )

        # Reviewer queue

        assigned = call(
            client,
            "POST",
            f"/v1/reviewer/requests/{request_id}/claim",
            token=reviewer_one,
        )

        check(
            assigned["status"] == "in_review"
            and assigned["reviewer_id"] == "reviewer-001",
            "Reviewer 001 claimed authorization",
        )

        # Admin reassignment

        reassigned = call(
            client,
            "POST",
            f"/v1/admin/requests/{request_id}/reassign",
            token=admin,
            body={
                "reviewer_id": "reviewer-002",
                "reason": "Synthetic workload reassignment",
            },
        )

        check(
            reassigned["reviewer_id"] == "reviewer-002",
            "Administrator reassigned to reviewer 002",
        )

        call(
            client,
            "GET",
            f"/v1/reviewer/requests/{request_id}",
            expected_status=404,
            token=reviewer_one,
        )

        check(
            True,
            "Former reviewer access revoked",
        )

        # Reviewer decision

        decisions = {
            "decisions": [
                {
                    "procedure_id": procedures[0]["id"],
                    "decision": "approved",
                },
                {
                    "procedure_id": procedures[1]["id"],
                    "decision": "denied",
                    "reason": "Synthetic denial reason",
                },
            ]
        }

        finalized = call(
            client,
            "POST",
            f"/v1/reviewer/requests/{request_id}/decision",
            token=reviewer_two,
            body=decisions,
        )

        check(
            finalized["status"] == "decided"
            and finalized["outcome"] == "partially_approved",
            "Reviewer finalized mixed procedure decisions",
        )

        # Provider visibility

        provider_view = call(
            client,
            "GET",
            f"/v1/provider/requests/{request_id}",
            token=provider,
        )

        check(
            provider_view["outcome"] == "partially_approved",
            "Provider can retrieve final outcome",
        )

        check(
            all(
                "decision_reason" not in procedure
                for procedure in provider_view["procedures"]
            ),
            "Internal reasoning excluded from provider response",
        )

        # Member visibility

        member_view = call(
            client,
            "GET",
            f"/v1/member/requests/{request_id}",
            token=member,
        )

        check(
            member_view["outcome"] == "partially_approved",
            "Member can retrieve final outcome",
        )

        check(
            "clinical_note" not in member_view
            and "diagnosis_code" not in member_view
            and all(
                "decision_reason" not in procedure
                for procedure in member_view["procedures"]
            ),
            "Member-facing clinical information redacted",
        )

        # Resource authorization boundaries

        call(
            client,
            "GET",
            f"/v1/member/requests/{request_id}",
            expected_status=404,
            token=other_member,
        )

        check(
            True,
            "Cross-member access blocked",
        )

        call(
            client,
            "GET",
            f"/v1/provider/requests/{request_id}",
            expected_status=404,
            token=other_provider,
        )

        check(
            True,
            "Cross-practice access blocked",
        )

        # Audit history

        audit = call(
            client,
            "GET",
            f"/v1/admin/requests/{request_id}/audit",
            token=admin,
        )

        expected_actions = [
            "submitted",
            "claimed",
            "reassigned",
            "decision_finalized",
        ]

        expected_actors = [
            "provider-hawaii",
            "reviewer-001",
            "admin-001",
            "reviewer-002",
        ]

        check(
            [event["action"] for event in audit] == expected_actions,
            "Complete business audit history",
        )

        check(
            [event["actor_id"] for event in audit] == expected_actors,
            "Audit actor attribution verified",
        )

        check(
            all(event["occurred_at"] for event in audit),
            "Audit timestamps verified",
        )

        # Finalization protection

        call(
            client,
            "POST",
            f"/v1/reviewer/requests/{request_id}/decision",
            expected_status=409,
            token=reviewer_two,
            body=decisions,
        )

        check(
            True,
            "Final decisions cannot be submitted again",
        )

        final_audit = call(
            client,
            "GET",
            f"/v1/admin/requests/{request_id}/audit",
            token=admin,
        )

        check(
            final_audit == audit,
            "Rejected finalization did not change audit history",
        )

        print("\n" + "=" * 55)
        print("DEMONSTRATION SUCCESSFUL")
        print(f"Authorization ID: {request_id}")
        print("Final status: decided")
        print("Outcome: partially_approved")
        print(f"Audit events: {len(final_audit)}")
        print("=" * 55)


if __name__ == "__main__":
    main()
