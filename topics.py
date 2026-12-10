# Topics a student can pick instead of typing a question.
# Each topic is searched with a fixed set of keywords that leases commonly use for it.
TOPICS = {
    "Lease dates": "lease term begins ends start end date commencement expiration",
    "Rent and payment": "monthly base rent payable due date payment",
    "Late fees": "late rent fee charge unpaid grace period",
    "Security deposit": "security deposit refund return deductions",
    "Other fees and charges": "fee charge cost parking amenity administrative returned payment",
    "Utilities": "utilities electricity gas water internet trash responsible",
    "Maintenance and repairs": "maintenance repair repairs responsible responsibilities landlord resident",
    "Pets": "pet pets animal fee deposit rent",
    "Early termination": "early termination terminate break lease fee notice",
    "Subletting and roommates": "sublet sublease subletting assignment roommate occupant",
    "Move-out and notice": "move-out vacate leave notice nonrenewal written intent days before",
    "Renewal": "renewal renew nonrenewal holdover month-to-month",
    "Landlord entry": "landlord entry enter access notice inspection",
    "Rules (noise, smoking, guests)": "quiet hours noise smoking vaping guests occupancy",
}


def topic_query(topic):
    return TOPICS[topic]
