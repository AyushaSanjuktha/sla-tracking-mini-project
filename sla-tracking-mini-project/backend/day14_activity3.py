import json

from ticket_api.email_extraction import (
    StructuredOutputError,
    extract_email_details,
)
from ticket_api.llm import LLMConfigError, LLMError


SAMPLE_EMAILS: list[dict[str, str]] = [
    {
        "subject": "Question about our latest invoice",
        "body": (
            "From: Priya Sharma <priya.sharma@northwind.example>\n"
            "Subject: Question about our latest invoice\n\n"
            "Hi support team,\n\n"
            "I noticed that our latest invoice for Northwind Traders includes "
            "a charge for 12 seats, but we only have 10 active users. Could "
            "you review this and send a corrected invoice?\n\n"
            "Thanks,\nPriya Sharma\n"
        ),
    },
    {
        "subject": "API returning 500 errors since this morning",
        "body": (
            "From: Daniel Okafor <daniel.okafor@brightline.example>\n"
            "Subject: API returning 500 errors since this morning\n\n"
            "Hello,\n\n"
            "Brightline Logistics integrates with your API for shipment "
            "updates, and since this morning every request returns a 500 "
            "error. Could someone check the service status and let us know "
            "what changed?\n\n"
            "Regards,\nDaniel Okafor\n"
        ),
    },
    {
        "subject": "Locked out of my account",
        "body": (
            "From: Mei Lin <mei.lin@harborview.example>\n"
            "Subject: Locked out of my account\n\n"
            "Hi team,\n\n"
            "I am locked out of my Harborview Clinic account after changing "
            "my password. Please help me regain access so I can finish "
            "reviewing this week's tickets.\n\n"
            "Best,\nMei Lin\n"
        ),
    },
    {
        "subject": "Pricing for 50 additional agent seats",
        "body": (
            "From: Carlos Mendes <carlos.mendes@summitretail.example>\n"
            "Subject: Pricing for 50 additional agent seats\n\n"
            "Hello sales team,\n\n"
            "Summit Retail is evaluating your platform for our support "
            "organization. Could you share pricing and onboarding details "
            "for 50 additional agent seats?\n\n"
            "Thank you,\nCarlos Mendes\n"
        ),
    },
    {
        "subject": "Feature request: export reports to CSV",
        "body": (
            "From: Aisha Bello <aisha.bello@greenfield.example>\n"
            "Subject: Feature request: export reports to CSV\n\n"
            "Hi,\n\n"
            "Greenfield Schools uses your reporting dashboard every week. We "
            "would like to export reports to CSV so we can share them with "
            "our finance team. Is this something you plan to support?\n\n"
            "Kind regards,\nAisha Bello\n"
        ),
    },
]


def main() -> int:
    print("Gemini Activity 3 - Structured Outputs\n")

    records: list[dict[str, object]] = []
    failures = 0

    for index, sample in enumerate(SAMPLE_EMAILS, start=1):
        print(f"Email {index}/{len(SAMPLE_EMAILS)}: {sample['subject']}")

        try:
            result = extract_email_details(sample["body"])
        except LLMConfigError as exc:
            print(f"Configuration error: {exc}")
            return 1
        except StructuredOutputError as exc:
            failures += 1
            print(f"  Extraction failed: {exc}\n")
            continue
        except LLMError as exc:
            failures += 1
            print(f"  Gemini request failed: {exc}\n")
            continue

        records.append(
            {
                "email": index,
                "subject": sample["subject"],
                **result.model_dump(),
            }
        )
        print(result.model_dump_json(indent=2))
        print()

    print("All validated results (JSON):")
    print(json.dumps(records, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
