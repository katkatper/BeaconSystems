import { useEffect, useState } from "react";
import { apiBlob, apiGet, apiPost } from "../api.jsx";
import { getSessionValue } from "../authSession.js";

export default function EvidenceSharing() {
    const [shares, setShares] = useState([]);
    const [initialError, setInitialError] = useState(false);
    const [notice, setNotice] = useState("");
    const [busy, setBusy] = useState(false);
    const user = Number(getSessionValue("user_id"));
    const agency = Number(getSessionValue("agency_id"));
    const approver = ["agency_admin", "supervisor"].includes(getSessionValue("role"));

    useEffect(() => {
        let active = true;
        apiGet("/evidence-shares/").then((rows) => {
            if (active) setShares(rows);
        }).catch(() => {
            if (active) setInitialError(true);
        });
        return () => { active = false; };
    }, []);

    async function run(action, message, refresh = true) {
        setBusy(true);
        setNotice("");
        try {
            await action();
            setNotice(message);
            if (refresh) setShares(await apiGet("/evidence-shares/"));
            setInitialError(false);
        } catch {
            setNotice("Could not complete the action. Refresh the list and verify the share details.");
        } finally {
            setBusy(false);
        }
    }

    function submit(event) {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        run(() => apiPost("/evidence-shares/", {
            evidence_id: Number(values.get("evidence")),
            recipient_id: Number(values.get("recipient")),
            reason: values.get("reason"),
            hours: Number(values.get("hours")),
        }), "Owning agency approved. Receiving agency approval is still required.");
    }

    function download(id) {
        run(async () => {
            const blob = await apiBlob(`/evidence-shares/${id}/file`);
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = `evidence-share-${id}.bin`;
            link.click();
            window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        }, "Download started.", false);
    }

    return <div className="users-page">
        <header className="users-header"><h1>Evidence Sharing</h1></header>
        <section className="users-panel onboarding-admin-panel" aria-busy={busy}>
            <p>Both agencies must approve. Only the named recipient can download the file. Sharing does not reveal the case.</p>
            {approver && <form className="supervisor-user-form" onSubmit={submit}>
                <label>Evidence ID<input name="evidence" type="number" min="1" required /></label>
                <label>Recipient user ID<input name="recipient" type="number" min="1" required /></label>
                <label>Hours until expiration<input name="hours" type="number" min="1" max="72" defaultValue="24" required /></label>
                <label>Reason<input name="reason" minLength={8} maxLength={500} required /></label>
                <button disabled={busy}>Approve as owning agency</button>
            </form>}
            <button type="button" disabled={busy} onClick={() => run(async () => setShares(await apiGet("/evidence-shares/")), "Shares refreshed.", false)}>Refresh shares</button>
            {initialError && <p role="alert">Could not load evidence shares.</p>}
            {notice && <p role="status">{notice}</p>}
            {!initialError && !shares.length && <p>No shares to display.</p>}
            {shares.map((share) => <div className="onboarding-request-row" key={share.share_id}>
                <span>Share #{share.share_id} · Agency {share.source_id} → {share.destination_id} · Recipient #{share.recipient_id} · {share.status} · Expires {new Date(share.expires_at).toLocaleString()}</span>
                {approver && agency === share.destination_id && user !== share.recipient_id && share.status === "pending" &&
                    <button disabled={busy} onClick={() => run(() => apiPost(`/evidence-shares/${share.share_id}/approve`, {}), "Receiving agency approved.")}>Approve as receiving agency</button>}
                {approver && [share.source_id, share.destination_id].includes(agency) && ["pending", "approved"].includes(share.status) &&
                    <button disabled={busy} onClick={() => run(() => apiPost(`/evidence-shares/${share.share_id}/revoke`, {}), "Share revoked.")}>Revoke share</button>}
                {user === share.recipient_id && share.status === "approved" &&
                    <button disabled={busy} onClick={() => download(share.share_id)}>Download shared file</button>}
            </div>)}
        </section>
    </div>;
}
