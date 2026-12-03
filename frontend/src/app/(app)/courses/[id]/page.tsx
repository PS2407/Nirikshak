import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { CourseView } from "./CourseView";

export default function CoursePage() {
  return (
    <Suspense fallback={<Loading />}>
      <CourseView />
    </Suspense>
  );
}
