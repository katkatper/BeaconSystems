import { apiGet, apiPut } from "../api.jsx";
import { getSessionValue } from "../authSession.js";
import { formatBirthDate } from "../formatBirthDate.js";
import React, { useEffect, useState } from "react";
import AuthenticatedImage from "../components/AuthenticatedImage.jsx";
import { useParams } from "react-router-dom";

const formatDate = (value) => {
    if (!value) {
        return "Not recorded";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "Not recorded";
    }

    return date.toLocaleDateString();
};

function SubjectProfile({ person }) {
    const sections = [
        ["Demographics", `Age ${person.age || "unknown"} | ${person.eye_color || "unknown"} eyes | ${person.hair_color || "unknown"} hair`],
        ["Residence", `${person.housing_status || "Housing unknown"} | ${person.primary_address || "No address recorded."}`],
        ["School", `${person.school_name || "No school recorded."}${person.school_address ? ` | ${person.school_address}` : ""}`],
        ["Work / Retirement", `${person.employer_name || person.employment_status || "No work status recorded."}${person.work_address ? ` | ${person.work_address}` : ""}`],
        ["Criminal History", person.criminal_history || "No criminal history notes recorded."],
        ["Warrants", person.warrants || "No warrant notes recorded."],
        ["Arrests", person.arrests || "No arrest notes recorded."],
        ["Charges", person.charges || "No charge notes recorded."],
        ["Convictions", person.convictions || "No conviction notes recorded."],
        ["Corrections History", person.corrections_history || "No corrections history recorded."],
        ["Known Associates", person.known_associates || "No known associates recorded."],
        ["Intelligence Notes", person.intelligence_notes || "No intelligence notes recorded."],
    ];

    return (
        <section className="person-profile-card subject-profile-card">
            <div className="subject-profile-header">
                <span>Subject Profile</span>
                <h2>Criminal History Summary</h2>
            </div>

            <div className="criminal-summary-grid">
                <div><span>Arrests</span><strong>{person.criminal_arrests_count || 0}</strong></div>
                <div><span>Felony Convictions</span><strong>{person.felony_convictions_count || 0}</strong></div>
                <div><span>Active Warrants</span><strong>{person.active_warrants_count || 0}</strong></div>
                <div><span>Protective Orders</span><strong>{person.protective_orders_count || 0}</strong></div>
                <div><span>Last Arrest</span><strong>{formatDate(person.last_arrest_date)}</strong></div>
                <div><span>Most Serious Offense</span><strong>{person.most_serious_offense || "Not recorded"}</strong></div>
            </div>

            <div className="subject-profile-section-grid">
                {sections.map(([title, detail]) => (
                    <article key={title}>
                        <strong>{title}</strong>
                        <p>{detail}</p>
                    </article>
                ))}
            </div>
        </section>
    );
}


function PersonDetail() {

    const { id } = useParams();
    const [person, setPerson] = useState(null);
    const [cases, setCases] = useState([]);
    const [birthDateNotice, setBirthDateNotice] = useState("");
    const [savingBirthDate, setSavingBirthDate] = useState(false);
    const canEditBirthDate = ["platform_admin", "investigator", "supervisor"].includes(getSessionValue("role"));

    async function saveBirthDate(event) {
        event.preventDefault();
        const dateOfBirth = new FormData(event.currentTarget).get("date_of_birth") || null;
        setSavingBirthDate(true);
        setBirthDateNotice("");
        try {
            await apiPut(`/persons/${id}`, { date_of_birth: dateOfBirth });
            setPerson(await apiGet(`/persons/${id}`));
            setBirthDateNotice("Date of birth saved.");
        } catch {
            setBirthDateNotice("Could not save date of birth. Check that it is not in the future.");
        } finally {
            setSavingBirthDate(false);
        }
    }

    useEffect(() => {
        apiGet(`/persons/${id}`)
            .then(data => {
                setPerson(data);
                return apiGet(`/cases/by-person/${id}`);
            })
            .then(caseData => {
                setCases(caseData);
            });
    }, [id]);

    if (!person) {
        return (
            <div className="person-detail-page">
                <p>Loading person profile...</p>
            </div>
        );
    }

    return (

        <div className="person-detail-page">
            <header className="person-detail-header">
                <h1>{person.first_name} {person.last_name}</h1>
            </header>

            <div className="person-detail-grid">
                <section className="person-profile-card person-profile-overview">
                    <div className="person-profile-photo">
                        {person.photo_url ? (
                            <AuthenticatedImage
                                src={person.photo_url}
                                alt={`${person.first_name} ${person.last_name}`}
                            />
                        ) : (
                            <span>No Photo</span>
                        )}
                    </div>

                    <div className="person-profile-details">
                        <h2>Profile</h2>
                        <p>Age: {person.age || "Unknown"}</p>
                        <p>DOB: {formatBirthDate(person.date_of_birth)}</p>
                        {canEditBirthDate && (
                            <form key={`${id}:${person.date_of_birth || ""}`} onSubmit={saveBirthDate}>
                                <label>Date of birth
                                    <input name="date_of_birth" type="date" defaultValue={person.date_of_birth || ""} />
                                </label>{" "}
                                <button disabled={savingBirthDate}>Save DOB</button>
                                {birthDateNotice && <span role="status">{birthDateNotice}</span>}
                            </form>
                        )}
                        <p>Eye Color: {person.eye_color || "Not recorded"}</p>
                        <p>Hair Color: {person.hair_color || "Not recorded"}</p>
                        <p>Height: {person.height || "Not recorded"}</p>
                        <p>Weight: {person.weight || "Not recorded"}</p>
                        <p>Risk Level: {person.risk_level || "Unknown"}</p>
                        <p>Status: {person.status || "Unknown"}</p>
                        <p>Housing: {person.housing_status || "Unknown"}</p>
                        <p>Address: {person.primary_address || "Not recorded"}</p>
                        <p>School: {person.school_name || "Not recorded"}</p>
                        <p>Work / Retirement: {person.employer_name || person.employment_status || "Not recorded"}</p>
                        <p>Last Seen: {person.last_seen_location || "Not recorded"}</p>
                        <p>{person.description || "No description recorded."}</p>
                    </div>
                </section>

                <section className="person-profile-card">
                    <h2>Related Cases</h2>

                    {cases.length === 0 && <p>No cases found.</p>}

                    {[...cases]
                        .sort((firstCase, secondCase) =>
                            (firstCase.case_number || "").localeCompare(secondCase.case_number || "")
                        )
                        .slice(0, 6)
                        .map((c) => (
                            <article key={c.case_id} className="queue-item">
                                <p>Case #: {c.case_number}</p>
                                <p>Status: {c.case_status}</p>

                                <button
                                    type="button"
                                    onClick={() => {
                                        window.location.href = `/cases/${c.case_id}`;
                                    }}
                                >
                                    Open Case
                                </button>
                            </article>
                        ))}
                </section>

                <SubjectProfile person={person} />
            </div>
        </div>
    );
}

export default PersonDetail;
