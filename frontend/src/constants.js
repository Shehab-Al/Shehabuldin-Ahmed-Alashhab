// Shared constants mirrored from the backend AI modules (backend/aicms/ai)
export const CONFIDENCE_THRESHOLD = 0.6
export const ESCALATION_THRESHOLD = 0.7
export const ROUTING = { 'Payment / Premium': 'Finance & Billing desk', 'Service Delay': 'Member Service supervisor', 'Technical Issue': 'IT Support', 'Insurance / Takaful': 'Insurance (Etiqa) desk', 'General Enquiries': 'Front counter' }
export const INTENTS = ['check_complaint_status', 'submit_insurance_enquiry', 'ask_renewal_date', 'ask_discount_eligibility', 'escalate_to_staff', 'greeting_general']
export const isOverdue = (c) => c.dueAt && !['Resolved', 'Closed', 'Cancelled'].includes(c.status) && new Date(c.dueAt) < new Date()
export const slaMet = (c) => (c.resolvedAt && c.dueAt ? new Date(c.resolvedAt) <= new Date(c.dueAt) : null)
