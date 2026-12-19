export type Photo = { media_id: number; url: string; mime?: string; original_name?: string };

export type User = {
  user_id: number;
  email: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  date_of_birth: string | null;
  university: string | null;
  faculty: string | null;
  study_year: number | null;
  home_city: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  locale: string;
  avatar_url: string | null;
};

export type Residency = {
  student_id: number;
  residency_id: number;
  property_id: number;
  property_name: string;
  room_id: number;
  room_number: string;
  floor: number | null;
  place_id: number;
  place_number: number;
};

export type StaffProperty = { property_id: number; name: string; city: string; role: "staff" | "technician" };

export type Me = {
  user: User;
  residency: Residency | null;
  staff_properties: StaffProperty[];
  is_superadmin: boolean;
};

export type AuthResponse = { access_token: string; token_type: string; me: Me };

export type Notification = {
  notification_id: number;
  kind: string;
  title: string;
  body: string;
  link: string | null;
  created_at: string;
  read_at: string | null;
};

export type RoomKind = "shared" | "block" | "ensuite" | "studio" | "accessible";

export type CatalogProperty = {
  property_id: number;
  name: string;
  city: string;
  address: string;
  description: string;
  amenities: string[];
  nearby_universities: string[];
  organization_name: string;
  organization_kind: "university" | "college" | "private";
  price_from: number | null;
  price_to: number | null;
  room_kinds: RoomKind[];
  free_places: number;
  cover_url: string | null;
};

export type RoomType = {
  room_type_id: number;
  name: string;
  kind: RoomKind;
  beds_per_room: number;
  area_m2: number | null;
  price_month: number;
  description: string;
  amenities: string[];
  free_places?: number;
  photos: Photo[];
  is_active?: boolean;
  sort_order?: number;
  rooms?: number;
};

export type Shelter = {
  shelter_id: number;
  name: string;
  address: string;
  description: string;
  capacity: number | null;
  walk_minutes: number | null;
  has_power: boolean;
  has_water: boolean;
  has_internet: boolean;
  is_accessible: boolean;
  lat: number | null;
  lng: number | null;
};

export type Period = {
  period_id: number;
  name: string;
  starts_on: string;
  ends_on: string;
  applications_open?: boolean;
};

export type PropertyDetail = Omit<CatalogProperty, "price_from" | "price_to" | "room_kinds" | "free_places"> & {
  rules: string;
  check_in_info: string;
  floors: number | null;
  lat: number | null;
  lng: number | null;
  contact_phone: string | null;
  contact_email: string | null;
  guest_hours_from: string;
  guest_hours_to: string;
  organization_id: number;
  photos: Photo[];
  room_types: RoomType[];
  shelters: Shelter[];
  periods: Period[];
};

export type Benefit = { code: string; label: string; points: number };

export type ApplicationStatus =
  | "submitted" | "offered" | "accepted" | "signed" | "checked_in"
  | "declined" | "rejected" | "cancelled" | "expired";

export type MyApplication = {
  application_id: number;
  status: ApplicationStatus;
  benefits: string[];
  benefits_verified: boolean;
  home_city: string;
  distance_km: number;
  message: string;
  offer_expires_at: string | null;
  rejection_reason: string;
  created_at: string;
  property_id: number;
  period_id: number;
  room_type_id: number | null;
  property_name: string;
  city: string;
  address: string;
  check_in_info: string;
  period_name: string;
  starts_on: string;
  ends_on: string;
  room_type_name: string | null;
  price_month: number | null;
  offered_room: string | null;
  offered_floor: number | null;
  offered_place: number | null;
  offered_room_type: string | null;
  offered_price: number | null;
  contract_id: number | null;
  contract_status: string | null;
  contract_number: string | null;
  documents: Photo[];
};

export type Contract = {
  contract_id: number;
  application_id: number;
  user_id: number;
  number: string;
  starts_on: string;
  ends_on: string;
  price_month: number;
  body: string;
  status: "pending_signature" | "signed" | "terminated";
  signed_at: string | null;
  signed_name: string | null;
  created_at: string;
  tenant_name: string;
  property_name: string;
};

export type Claim = {
  claim_id: number;
  room_number: string;
  status: "pending" | "approved" | "rejected" | "cancelled";
  rejection_reason: string;
  created_at: string;
  property_name: string;
};

export type ConditionItem = { item: string; state: "ok" | "issue" | "missing"; note?: string };

export type Tenancy = Residency & {
  started_at: string;
  contract_id: number | null;
  address: string;
  city: string;
  rules: string;
  check_in_info: string;
  contact_phone: string | null;
  contact_email: string | null;
  guest_hours_from: string;
  guest_hours_to: string;
  overnight_guest_limit: number;
  room_type: string | null;
  price_month: number | null;
  contract_number: string | null;
  contract_ends_on: string | null;
  roommates: { first_name: string; last_initial: string; place_number: number; avatar_url: string | null }[];
  condition_report: {
    report_id: number;
    items: ConditionItem[];
    notes: string;
    submitted_at: string;
    reviewed_at: string | null;
    photos: Photo[];
  } | null;
  condition_items: string[];
};

export type BuildingStatus = {
  power: "on" | "off" | "generator";
  water: "ok" | "limited" | "off";
  heating: "ok" | "limited" | "off";
  internet: "ok" | "limited" | "off";
  alert_active: boolean;
  note: string;
  updated_at: string | null;
  updated_by_name: string | null;
};

export type AlertStatus = { active: boolean; source: string; region: string | null; updated_at: string | null };

export type EmergencyContact = {
  contact_id: number;
  kind: "emergency" | "support" | "staff";
  title: string;
  phone: string;
  description: string;
  property_id: number | null;
};

export type Safety = {
  building: BuildingStatus;
  alert: AlertStatus;
  shelters: Shelter[];
  contacts: EmergencyContact[];
};

export type MaintenanceState = "new" | "assigned" | "in_progress" | "resolved" | "closed" | "cancelled";
export type Priority = "low" | "normal" | "high" | "emergency";

export type MaintenanceRequest = {
  request_id: number;
  property_id: number;
  category: string;
  description: string;
  state: MaintenanceState;
  priority: Priority;
  location: "room" | "common";
  location_note: string;
  permission_to_enter: boolean;
  response: string;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  rating: number | null;
  rating_comment: string;
  author_id: number;
  author_name: string;
  author_phone: string | null;
  room_number: string | null;
  floor: number | null;
  assigned_to: number | null;
  assignee_name: string | null;
  photos: Photo[];
  history: { state: MaintenanceState; comment: string; changed_at: string; changed_by_name: string | null }[];
};

export type Announcement = {
  announcement_id: number;
  title: string;
  body: string;
  priority: "normal" | "important" | "urgent";
  requires_ack: boolean;
  pinned: boolean;
  floor: number | null;
  created_at: string;
  author_name: string;
  read_at: string | null;
  acknowledged_at: string | null;
  stats?: { audience: number; reads: number; acks: number };
};

export type EventItem = {
  event_id: number;
  title: string;
  description: string;
  location: string;
  starts_at: string;
  ends_at: string | null;
  capacity: number | null;
  cancelled_at: string | null;
  organizer: string;
  going: number;
  is_going: boolean;
};

export type MarketItem = {
  item_id: number;
  kind: "give" | "sell" | "want";
  title: string;
  description: string;
  price: number | null;
  contact: string;
  status: string;
  created_at: string;
  author_id: number;
  author_name: string;
  author_room: string | null;
  photos: Photo[];
  avatar_url: string | null;
  is_mine: boolean;
};

export type Channel = {
  channel_id: number;
  kind: "property" | "floor";
  floor: number | null;
  name: string;
  last_body: string | null;
  last_at: string | null;
  last_author: string | null;
  unread: number;
};

export type Message = {
  message_id: number;
  channel_id: number;
  body: string;
  reply_to_id: number | null;
  created_at: string;
  deleted_at: string | null;
  author_id: number;
  author_name: string;
  author_room: string | null;
  author_is_staff: boolean;
  reply_body: string | null;
  reply_author: string | null;
  avatar_url: string | null;
};

export type Parcel = {
  parcel_id: number;
  carrier: "nova_poshta" | "ukrposhta" | "meest" | "other";
  tracking_number: string;
  note: string;
  pickup_code?: string;
  status: "awaiting" | "collected" | "returned";
  received_at: string;
  collected_at: string | null;
  user_id?: number;
  recipient_name?: string;
  room_number?: string;
};

export type FacilityKind = "laundry" | "dryer" | "kitchen" | "study_room" | "gym" | "other";

export type Facility = {
  facility_id: number;
  property_id: number;
  name: string;
  kind: FacilityKind;
  floor: number | null;
  slot_minutes: number;
  opens_at: string;
  closes_at: string;
  max_active_per_user: number;
  is_active: boolean;
  bookings_today?: number;
};

export type Slot = {
  starts_at: string;
  ends_at: string;
  state: "free" | "booked" | "mine" | "past";
  booking_id: number | null;
  booked_by: string | null;
};

export type Booking = {
  booking_id: number;
  starts_at: string;
  ends_at: string;
  facility_id: number;
  name: string;
  kind: FacilityKind;
};

export type GuestVisit = {
  visit_id: number;
  guest_name: string;
  guest_phone: string;
  starts_at: string;
  ends_at: string;
  overnight: boolean;
  status: "pending" | "approved" | "rejected" | "checked_in" | "checked_out" | "cancelled";
  staff_note: string;
  created_at: string;
  host_id: number;
  host_name: string;
  room_number: string | null;
};

export type HomeResident = {
  resident: true;
  building: BuildingStatus;
  alert: AlertStatus;
  nearest_shelter: Pick<Shelter, "shelter_id" | "name" | "address" | "walk_minutes"> | null;
  announcements: Pick<Announcement, "announcement_id" | "title" | "priority" | "requires_ack" | "created_at" | "read_at" | "acknowledged_at">[];
  parcels: { parcel_id: number; carrier: Parcel["carrier"]; pickup_code: string; received_at: string }[];
  bookings: { booking_id: number; starts_at: string; ends_at: string; name: string; kind: FacilityKind }[];
  requests: { request_id: number; category: string; state: MaintenanceState; updated_at: string }[];
  events: { event_id: number; title: string; starts_at: string; location: string; is_going: boolean }[];
  guests_today: number;
  condition_report_due: boolean;
};

export type HomeApplicant = {
  resident: false;
  applications: { application_id: number; status: ApplicationStatus; offer_expires_at: string | null; property_name: string; period_name: string }[];
  claim: { claim_id: number; status: string; room_number: string } | null;
};
