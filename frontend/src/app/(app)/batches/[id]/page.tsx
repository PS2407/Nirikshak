import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { BatchView } from "./BatchView";

export default function BatchPage() {
  return (
    <Suspense fallback={<Loading />}>
      <BatchView />
    </Suspense>
  );
}
