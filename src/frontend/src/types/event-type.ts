export interface PublicEventType {
  id: string;
  name: string;
  duration_minutes: number;
  description: string;
}

export interface EventType extends PublicEventType {
  is_active: boolean;
  booking_url: string;
}

export type EventTypeInput = Omit<EventType, "id" | "booking_url">;
