import React, { useEffect, useState } from "react";
import { apiGet, apiPost } from "../api.jsx";
import { getSessionValue } from "../authSession.js";

const distributionOptions = [
    "Patrol", "Detectives", "Supervisors", "Dispatch", "State Police",
    "Partner Agencies", "FBI", "Fusion Center", "Crime Lab",
    "Medical Examiner", "Hospitals",
];

const fetchBolos = async () => {
    const [active, drafts] = await Promise.all([apiGet("/bolos/"), apiGet("/bolos/?status=draft")]);
    return { active, drafts };
};

function BoloBoard() {
    const [lists, setBolos] = useState({ active: [], drafts: [] });
    const [view, setView] = useState("active");
    const [approvingId, setApprovingId] = useState(null);
    const bolos = lists[view];
    const isSupervisor = getSessionValue("role") === "supervisor";
    const [showMoreBolos, setShowMoreBolos] = useState(false);
    const [form, setForm] = useState({
        case_id: "",
        title: "",
        person_name: "",
        last_known_location: "",
        description: "",
        vehicle: "",
        vehicle_year: "",
        vehicle_make: "",
        vehicle_model: "",
        vehicle_color: "",
        plate_number: "",
        plate_state: "",
        occupants: "",
        photo_url: "",
        risk_level: "high",
        distribution: ["Patrol", "Detectives", "Supervisors", "Dispatch"],
        expires_at: "",
    });
    const [message, setMessage] = useState("");

    const approveBolo = async (bolo) => {
        if (approvingId !== null || !window.confirm(`Approve and activate "${bolo.title}"?`)) return;
        setApprovingId(bolo.bolo_id);
        try {
            const approved = await apiPost(`/bolos/${bolo.bolo_id}/approve`, {});
            setBolos((current) => ({
                active: [approved, ...current.active],
                drafts: current.drafts.filter((item) => item.bolo_id !== approved.bolo_id),
            }));
            setView("active");
            setShowMoreBolos(false);
            setMessage("BOLO approved and activated.");
        } catch (error) {
            setMessage(error.message || "Could not approve the BOLO.");
        } finally {
            setApprovingId(null);
        }
    };

    useEffect(() => {
        let isMounted = true;

        fetchBolos()
            .then((data) => {
                if (isMounted) {
                    setBolos(data);
                }
            })
            .catch((err) => {
                console.error(err);

                if (isMounted) {
                    setMessage("Could not load BOLO alerts");
                }
            });

        return () => {
            isMounted = false;
        };
    }, []);

    const handleChange = (event) => {
        const { name, value, type, checked } = event.target;

        setForm((current) => ({
            ...current,
            [name]: type === "checkbox" ? checked : value,
        }));
    };

    const toggleDistribution = (recipient) => {
        setForm((current) => ({
            ...current,
            distribution: current.distribution.includes(recipient)
                ? current.distribution.filter((item) => item !== recipient)
                : [...current.distribution, recipient],
        }));
    };

    const createBolo = async (event) => {
        event.preventDefault();
        setMessage("");

        const partnerRecipients = ["State Police", "Partner Agencies", "FBI", "Fusion Center", "Crime Lab", "Medical Examiner", "Hospitals"];
        const structuredDescription = [
            form.description,
            form.vehicle && `Vehicle: ${form.vehicle}`,
            form.occupants && `Occupants: ${form.occupants}`,
            form.photo_url && `Photo: ${form.photo_url}`,
            `Distribution: ${form.distribution.join(", ") || "No recipients selected"}`,
        ].filter(Boolean).join("\n\n");
        const payload = {
            case_id: form.case_id.trim(),
            title: form.title,
            person_name: form.person_name,
            last_known_location: form.last_known_location,
            description: structuredDescription,
            risk_level: form.risk_level,
            share_with_partners: form.distribution.some((recipient) => partnerRecipients.includes(recipient)),
            expires_at: form.expires_at || null,
            vehicle_year: form.vehicle_year ? Number(form.vehicle_year) : null,
            vehicle_make: form.vehicle_make || null,
            vehicle_model: form.vehicle_model || null,
            vehicle_color: form.vehicle_color || null,
            plate_number: form.plate_number || null,
            plate_state: form.plate_state || null,
            vehicle_identifiers: form.vehicle || null,
        };

        try {
            const draft = await apiPost("/bolos/", payload);
            setBolos((current) => ({ ...current, drafts: [draft, ...current.drafts] }));
        } catch (error) {
            setMessage(error.message || "Could not create BOLO alert");
            return;
        }

        setForm({
            case_id: "",
            title: "",
            person_name: "",
            last_known_location: "",
            description: "",
            vehicle: "",
            vehicle_year: "",
            vehicle_make: "",
            vehicle_model: "",
            vehicle_color: "",
            plate_number: "",
            plate_state: "",
            occupants: "",
            photo_url: "",
            risk_level: "high",
            distribution: ["Patrol", "Detectives", "Supervisors", "Dispatch"],
            expires_at: "",
        });

        setView("drafts");
        setShowMoreBolos(false);
        setMessage("BOLO draft saved. A supervisor must approve it before it becomes active.");
    };

    return (
        <div className="bolo-page">
            <div className="bolo-header">
                <h1>BOLO Board</h1>
            </div>

            {message && <p className="alert-banner" role="status">{message}</p>}

            <div className="bolo-layout">
                <section className="bolo-panel">
                    <h2>Create BOLO Draft</h2>

                    <form className="bolo-form bolo-workflow-form" onSubmit={createBolo}>
                        <fieldset>
                            <legend>General Information</legend>
                        <input
                            name="case_id"
                            value={form.case_id}
                            onChange={handleChange}
                            placeholder="Case ID or case number"
                            aria-label="Case ID or case number"
                            required
                        />

                        <input
                            name="title"
                            value={form.title}
                            onChange={handleChange}
                            placeholder="BOLO Title"
                            aria-label="BOLO title"
                            required
                        />

                        <input
                            name="person_name"
                            value={form.person_name}
                            onChange={handleChange}
                            placeholder="Person Name"
                        />

                        <input
                            name="last_known_location"
                            value={form.last_known_location}
                            onChange={handleChange}
                            placeholder="Last Known Location"
                        />

                        <textarea
                            name="description"
                            value={form.description}
                            onChange={handleChange}
                            placeholder="Description"
                            aria-label="BOLO description"
                            required
                        />

                        <select
                            name="risk_level"
                            aria-label="BOLO risk level"
                            value={form.risk_level}
                            onChange={handleChange}
                        >
                            <option value="critical">Critical</option>
                            <option value="high">High</option>
                            <option value="medium">Medium</option>
                            <option value="low">Low</option>
                        </select>
                        </fieldset>

                        <fieldset>
                            <legend>Vehicle</legend>
                            <div className="bolo-vehicle-grid">
                                <input name="vehicle_year" type="number" min="1900" max="2100" value={form.vehicle_year} onChange={handleChange} placeholder="Year" />
                                <input name="vehicle_make" value={form.vehicle_make} onChange={handleChange} placeholder="Make" />
                                <input name="vehicle_model" value={form.vehicle_model} onChange={handleChange} placeholder="Model" />
                                <input name="vehicle_color" value={form.vehicle_color} onChange={handleChange} placeholder="Color" />
                                <input name="plate_number" value={form.plate_number} onChange={handleChange} placeholder="License plate" />
                                <input name="plate_state" value={form.plate_state} onChange={handleChange} placeholder="Plate state" />
                            </div>
                            <textarea name="vehicle" value={form.vehicle} onChange={handleChange} placeholder="VIN and distinguishing features" />
                        </fieldset>

                        <fieldset>
                            <legend>Occupants</legend>
                            <textarea name="occupants" value={form.occupants} onChange={handleChange} placeholder="Names, descriptions, roles, cautions, and known associates" />
                        </fieldset>

                        <fieldset>
                            <legend>Photo</legend>
                            <input name="photo_url" value={form.photo_url} onChange={handleChange} placeholder="Approved photo or secure file URL" />
                        </fieldset>

                        <fieldset>
                            <legend>Distribution · Send To</legend>
                            <div className="bolo-distribution-grid">
                                {distributionOptions.map((recipient) => (
                                    <label key={recipient}>
                                        <input
                                            type="checkbox"
                                            checked={form.distribution.includes(recipient)}
                                            onChange={() => toggleDistribution(recipient)}
                                        />
                                        {recipient}
                                    </label>
                                ))}
                            </div>
                        </fieldset>

                        <fieldset>
                            <legend>Expiration</legend>
                        <input
                            type="datetime-local"
                            name="expires_at"
                            aria-label="BOLO expiration date and time"
                            value={form.expires_at}
                            onChange={handleChange}
                        />
                        </fieldset>

                        <button type="submit">Save BOLO Draft</button>
                    </form>
                </section>

                <section className="bolo-panel">
                    <h2>{view === "active" ? "Active BOLO Alerts" : "BOLO Drafts Awaiting Approval"}</h2>
                    <div className="case-action-row" aria-label="BOLO lists" role="group">
                        <button type="button" aria-pressed={view === "active"} onClick={() => { setView("active"); setShowMoreBolos(false); }}>Active BOLOs</button>
                        <button type="button" aria-pressed={view === "drafts"} onClick={() => { setView("drafts"); setShowMoreBolos(false); }}>Drafts</button>
                    </div>

                    <div className="bolo-list">
                        {bolos.length === 0 ? (
                            <p>{view === "active" ? "No active BOLO alerts." : "No BOLO drafts awaiting approval."}</p>
                        ) : (
                            bolos.slice(0, showMoreBolos ? 6 : 2).map((bolo) => (
                                <article key={bolo.bolo_id} className="bolo-card">
                                    <div className="bolo-card-topline">
                                        <strong>{bolo.title}</strong>
                                        <span className={`priority-badge priority-${bolo.risk_level}`}>
                                            {bolo.risk_level}
                                        </span>
                                    </div>

                                    <p>{bolo.description}</p>

                                    {(bolo.plate_number || bolo.vehicle_make || bolo.vehicle_model) && (
                                        <p>
                                            Vehicle: {[bolo.vehicle_year, bolo.vehicle_color, bolo.vehicle_make, bolo.vehicle_model]
                                                .filter(Boolean).join(" ") || "Details recorded"}
                                            {bolo.plate_number ? ` · Plate ${bolo.plate_number}${bolo.plate_state ? ` (${bolo.plate_state})` : ""}` : ""}
                                        </p>
                                    )}

                                    <small>
                                        {bolo.case_number ? `Case number: ${bolo.case_number}` : `Case ID: ${bolo.case_id}`}
                                        {bolo.person_name ? ` | ${bolo.person_name}` : ""}
                                        {bolo.last_known_location
                                            ? ` | ${bolo.last_known_location}`
                                            : ""}
                                        {bolo.expires_at ? ` | Expires ${new Date(bolo.expires_at).toLocaleString()}` : ""}
                                    </small>
                                    {view === "drafts" && isSupervisor && (
                                        <button type="button" disabled={approvingId !== null} onClick={() => approveBolo(bolo)}>
                                            {approvingId === bolo.bolo_id ? "Approving…" : "Approve & Activate"}
                                        </button>
                                    )}
                                </article>
                            ))
                        )}
                        {bolos.length > 2 && (
                            <button
                                type="button"
                                className="list-toggle-button"
                                onClick={() => setShowMoreBolos((current) => !current)}
                            >
                                {showMoreBolos ? "Show fewer" : `Show ${Math.min(4, bolos.length - 2)} more BOLOs`}
                            </button>
                        )}
                    </div>
                </section>
            </div>
        </div>
    );
}

export default BoloBoard;
