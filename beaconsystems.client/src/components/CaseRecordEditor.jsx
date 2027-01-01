import { useState } from "react";

export default function CaseRecordEditor({ label, record, fields, onSave }) {
    const [editing, setEditing] = useState(false);
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState("");

    async function submit(event) {
        event.preventDefault();
        if (busy) return;
        const form = new FormData(event.currentTarget);
        const changes = {};
        for (const [key, , type, required] of fields) {
            const value = String(form.get(key)).trim();
            if (!value && required) {
                setMessage("Complete all required fields.");
                return;
            }
            if (value === String(record[key] ?? "")) continue;
            changes[key] = (type === "number" && value) ? Number(value)
                : (!value && ["date", "number"].includes(type)) ? null : value;
        }
        setBusy(true);
        setMessage("");
        try {
            if (Object.keys(changes).length) await onSave(changes);
            setEditing(false);
            setMessage("Changes saved.");
        } catch (error) {
            setMessage(error.status === 403 || error.status === 404
                ? "You don’t have permission to edit this record."
                : "Could not save the changes. Check the fields and try again.");
        } finally {
            setBusy(false);
        }
    }

    return <div className="case-record-editor">
        {!editing ? <button type="button" onClick={() => { setMessage(""); setEditing(true); }}>{label}</button> :
            <form className="case-record-edit-form" onSubmit={submit} aria-busy={busy}>
                {fields.map(([key, title, type, required]) => <label key={key}>
                    {title}
                    {type === "textarea"
                        ? <textarea name={key} defaultValue={record[key] ?? ""} maxLength={4000} required={required} />
                        : <input name={key} type={type} defaultValue={record[key] ?? ""} required={required} min={type === "number" ? 0 : undefined} step={key === "weight" ? "any" : undefined} />}
                </label>)}
                <div className="case-action-row">
                    <button disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
                    <button type="button" disabled={busy} onClick={() => { setEditing(false); setMessage(""); }}>Cancel</button>
                </div>
            </form>}
        {message && <p role="status">{message}</p>}
    </div>;
}
