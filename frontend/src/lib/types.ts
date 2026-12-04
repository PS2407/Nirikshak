export type Role = "owner" | "director" | "module_lead" | "faculty" | "student";
export type BatchMode = "online" | "offline";

export const ROLE_LABELS: Record<Role, string> = {
  owner: "Owner",
  director: "Director",
  module_lead: "Module lead",
  faculty: "Faculty",
  student: "Student",
};

export interface RoleOut {
  id: number;
  role: Role;
  centre_id: number | null;
  centre_name: string | null;
  course_id: number | null;
  course_code: string | null;
}

export interface Me {
  id: number;
  email: string;
  full_name: string;
  prn: string | null;
  must_change_password: boolean;
  primary_role: Role | null;
  roles: RoleOut[];
}

export interface Centre {
  id: number;
  code: string;
  name: string;
  city: string | null;
  is_active: boolean;
}

export interface Module {
  id: number;
  course_id: number;
  code: string;
  name: string;
  description: string | null;
  sequence: number;
  hours: number | null;
  is_active: boolean;
}

export interface Course {
  id: number;
  code: string;
  name: string;
  description: string | null;
  is_active: boolean;
  module_count: number;
}

export interface CourseDetail extends Course {
  modules: Module[];
}

export interface UserBrief {
  id: number;
  full_name: string;
  email: string;
}

export interface Batch {
  id: number;
  centre_id: number;
  centre_name: string;
  course_id: number;
  course_code: string;
  course_name: string;
  name: string;
  mode: BatchMode;
  start_date: string;
  end_date: string | null;
  is_active: boolean;
  student_count: number;
  can_manage: boolean;
}

export interface Offering {
  id: number;
  module_id: number;
  module_code: string;
  module_name: string;
  sequence: number;
  start_date: string | null;
  end_date: string | null;
  faculty: UserBrief[];
}

export interface BatchDetail extends Batch {
  offerings: Offering[];
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  prn: string | null;
  phone: string | null;
  is_active: boolean;
  must_change_password: boolean;
  last_login_at: string | null;
  roles: RoleOut[];
}

export interface CreatedAccount {
  user: User;
  temporary_password: string | null;
}

export interface StudentRow {
  user_id: number;
  prn: string | null;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  enrollment_status: "active" | "withdrawn";
  last_login_at: string | null;
}

export interface BulkUploadResult {
  dry_run: boolean;
  total_rows: number;
  created: number;
  enrolled_existing: number;
  already_enrolled: number;
  errors: { row: number; message: string }[];
  credentials: { prn: string; full_name: string; email: string; temporary_password: string }[];
  columns: Partial<Record<"prn" | "full_name" | "email" | "phone", string>>;
}

export interface Dashboard {
  primary_role: Role | null;
  stats: { label: string; value: number }[];
  alerts: string[];
  teaching: {
    offering_id: number;
    batch_id: number;
    batch_name: string;
    course_code: string;
    mode: BatchMode;
    module_code: string;
    module_name: string;
    start_date: string | null;
    end_date: string | null;
    student_count: number;
  }[];
  my_batches: {
    batch_id: number;
    batch_name: string;
    course_code: string;
    course_name: string;
    mode: BatchMode;
    modules: {
      module_code: string;
      module_name: string;
      start_date: string | null;
      end_date: string | null;
      faculty: string[];
    }[];
  }[];
}
