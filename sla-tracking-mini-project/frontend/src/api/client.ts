import { clearToken, getToken, setToken } from "../auth/token";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type TicketPriority = "low" | "medium" | "high";
export type TicketStatus = "open" | "in_progress" | "resolved" | "closed";

export type Ticket = {
  id: number;
  title: string;
  description: string;
  priority: TicketPriority;
  status: TicketStatus;
  user_id: number;
  assignee_id: number | null;
  created_at: string;
  due_at: string;
};

export type TicketListResponse = {
  total: number;
  limit: number;
  offset: number;
  items: Ticket[];
};

export type Comment = {
  id: number;
  user_id: number;
  body: string;
};

export type PriorityCounts = {
  low: number;
  medium: number;
  high: number;
};

export type SlaDashboard = {
  open_count: number;
  overdue_count: number;
  due_soon_count: number;
  open_by_priority: PriorityCounts;
};

export class AuthenticationError extends Error {
  constructor(message = "Please log in to continue.") {
    super(message);
    this.name = "AuthenticationError";
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401) {
    clearToken();
    throw new AuthenticationError();
  }

  if (!response.ok) {
    let detail = "Request failed";

    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) {
        detail = body.detail;
      }
    } catch {
      detail = "Request failed";
    }

    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function login(
  email: string,
  password: string
): Promise<void> {
  const body = new URLSearchParams({ username: email, password });

  const response = await fetch(`${API_URL}/token`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body,
  });

  if (response.status === 401) {
    throw new AuthenticationError("Invalid email or password.");
  }

  if (!response.ok) {
    throw new Error("Login failed. Please try again.");
  }

  const data = (await response.json()) as { access_token: string };
  setToken(data.access_token);
}

export async function getTickets(params?: {
  status?: string;
  priority?: string;
  overdue?: boolean;
  limit?: number;
  offset?: number;
}): Promise<TicketListResponse> {
  const query = new URLSearchParams();

  if (params?.status) query.set("status", params.status);
  if (params?.priority) query.set("priority", params.priority);
  if (params?.overdue !== undefined) {
    query.set("overdue", String(params.overdue));
  }

  query.set("limit", String(params?.limit ?? 10));
  query.set("offset", String(params?.offset ?? 0));

  return request<TicketListResponse>(`/tickets?${query.toString()}`);
}

export async function createTicket(ticket: {
  title: string;
  description: string;
  priority: TicketPriority;
  user_id?: number;
}): Promise<Ticket> {
  return request<Ticket>("/tickets", {
    method: "POST",
    body: JSON.stringify(ticket),
  });
}

export async function getTicket(id: number): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}`);
}

export async function updateTicket(
  id: number,
  data: {
    status?: TicketStatus;
    priority?: TicketPriority;
    assignee_id?: number | null;
  }
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export async function getComments(ticketId: number): Promise<Comment[]> {
  return request<Comment[]>(`/tickets/${ticketId}/comments`);
}

export async function createComment(
  ticketId: number,
  comment: { body: string; user_id?: number }
): Promise<Comment> {
  return request<Comment>(`/tickets/${ticketId}/comments`, {
    method: "POST",
    body: JSON.stringify(comment),
  });
}

export async function getSlaDashboard(): Promise<SlaDashboard> {
  return request<SlaDashboard>("/dashboard/sla");
}
