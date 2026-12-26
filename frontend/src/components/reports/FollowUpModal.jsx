import { useEffect, useState } from 'react';
import { Edit2, Plus } from 'lucide-react';
import { Button, Input, Modal, Select } from '../ui';

const TEAM_MEMBERS = [
  { value: 'Alex Morgan', label: 'Alex Morgan (Retention Lead)' },
  { value: 'Priya Nair', label: 'Priya Nair (Senior CSM)' },
  { value: 'Jordan Lee', label: 'Jordan Lee (Account Strategist)' },
];

export function FollowUpModal({ customer, isOpen, onClose, onSaveFollowUp }) {
  const [assignedMember, setAssignedMember] = useState('Alex Morgan');
  const [followUpDate, setFollowUpDate] = useState('2026-12-26');
  const [newNote, setNewNote] = useState('');
  const [editingNoteId, setEditingNoteId] = useState(null);
  const [editingNoteText, setEditingNoteText] = useState('');

  useEffect(() => {
    if (!customer) return;
    setAssignedMember(customer.assignedMember || 'Alex Morgan');
    setFollowUpDate(customer.followUpDate || '2026-12-26');
    setNewNote('');
    setEditingNoteId(null);
    setEditingNoteText('');
  }, [customer]);

  if (!customer) return null;

  const handleSaveMeta = () => {
    onSaveFollowUp?.(customer.id, {
      assignedMember,
      followUpDate,
      newNote: newNote.trim() || null,
    });
    setNewNote('');
  };

  const handleSaveEditedNote = (noteId) => {
    if (!editingNoteText.trim()) return;
    onSaveFollowUp?.(customer.id, {
      assignedMember,
      followUpDate,
      editedNote: { id: noteId, text: editingNoteText.trim() },
    });
    setEditingNoteId(null);
    setEditingNoteText('');
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Follow-Up & History — ${customer.name}`}
      subtitle={`${customer.id} · Current Status: ${customer.retentionStatus}`}
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={onClose}>
            Close
          </Button>
          <Button size="sm" onClick={handleSaveMeta}>
            <Plus className="h-3.5 w-3.5" />
            Save Follow-Up
          </Button>
        </>
      }
    >
      <div className="max-h-[65vh] space-y-4 overflow-y-auto pr-1">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Select
            id="followup-member"
            label="Assigned Team Member"
            value={assignedMember}
            onChange={(e) => setAssignedMember(e.target.value)}
            options={TEAM_MEMBERS}
          />
          <Input
            id="followup-date"
            type="date"
            label="Follow-Up Date"
            value={followUpDate}
            onChange={(e) => setFollowUpDate(e.target.value)}
          />
        </div>

        <div>
          <label
            htmlFor="new-followup-note"
            className="mb-1.5 block text-xs font-medium text-[#94A3B8]"
          >
            Add Follow-Up Note
          </label>
          <textarea
            id="new-followup-note"
            rows={2}
            placeholder="Record outreach summary, customer response, or next steps..."
            value={newNote}
            onChange={(e) => setNewNote(e.target.value)}
            className="w-full rounded-xl border border-[#263247] bg-[#0B0F19] px-3 py-2 text-sm text-[#F1F5F9] placeholder-[#64748B] focus:border-[#3B82F6] focus:outline-none focus:ring-2 focus:ring-[#3B82F6]/25"
          />
        </div>

        {/* Notes List (View & Edit) */}
        <div className="space-y-2">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-[#94A3B8]">
            Follow-Up Notes
          </h4>
          {(customer.notes || []).length === 0 ? (
            <p className="text-xs text-[#64748B]">No notes recorded yet.</p>
          ) : (
            (customer.notes || []).map((note) => (
              <div
                key={note.id}
                className="rounded-xl border border-[#263247] bg-[#192337]/60 p-2.5 text-xs"
              >
                {editingNoteId === note.id ? (
                  <div className="space-y-2">
                    <input
                      type="text"
                      value={editingNoteText}
                      onChange={(e) => setEditingNoteText(e.target.value)}
                      className="w-full rounded-lg border border-[#263247] bg-[#0B0F19] px-2.5 py-1 text-xs text-[#F1F5F9]"
                    />
                    <div className="flex justify-end gap-1.5">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setEditingNoteId(null)}
                      >
                        Cancel
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => handleSaveEditedNote(note.id)}
                      >
                        Update
                      </Button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-[#E2E8F0]">{note.text}</p>
                      <button
                        type="button"
                        onClick={() => {
                          setEditingNoteId(note.id);
                          setEditingNoteText(note.text);
                        }}
                        className="shrink-0 rounded p-1 text-[#94A3B8] hover:bg-[#22304A] hover:text-[#F1F5F9]"
                        aria-label="Edit note"
                      >
                        <Edit2 className="h-3 w-3" />
                      </button>
                    </div>
                    <p className="mt-1 text-[11px] text-[#64748B]">
                      {note.author} · {note.createdAt}
                    </p>
                  </>
                )}
              </div>
            ))
          )}
        </div>

        {/* Action & Status History */}
        <div className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-[#94A3B8]">
            Action &amp; Status History
          </h4>
          <ul className="space-y-1.5">
            {(customer.history || []).map((item) => (
              <li
                key={item.id}
                className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 px-3 py-2 text-xs"
              >
                <span className="font-medium text-[#E2E8F0]">{item.detail}</span>
                <p className="text-[11px] text-[#64748B]">
                  {item.type} · {item.actor} · {item.timestamp}
                </p>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Modal>
  );
}
