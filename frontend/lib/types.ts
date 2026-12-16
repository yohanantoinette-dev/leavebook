export type Person = { id: number; name: string };
export type User = Person & {
  email: string;
  role: "employee" | "manager";
  manager: Person | null;
};
export type LeaveType = "annual" | "sick" | "unpaid";
export type Status = "pending" | "approved" | "rejected" | "cancelled";

export type HistoryEvent = {
  id: number;
  action: "submitted" | "approved" | "rejected" | "cancelled";
  actor: Person;
  note: string;
  created_at: string;
};

export type Balance = {
  year: number;
  allowance: number;
  approved: number;
  pending: number;
  available: number;
};

export type LeaveRequest = {
  id: number;
  employee: Person;
  leave_type: LeaveType;
  start_date: string;
  end_date: string;
  working_days: number;
  reason: string;
  status: Status;
  created_at: string;
  history: HistoryEvent[];
  can_cancel: boolean;
  can_decide: boolean;
  unread: boolean; // a decision the employee has not opened yet
  // Only sent to the employee's manager.
  balances?: Balance[];
  team_away?: { id: number; name: string; start_date: string; end_date: string; status: Status }[];
};

export type Preview = {
  problems: Record<string, string>;
  working_days: number | null;
  years: { year: number; days: number; remaining: number }[];
};
