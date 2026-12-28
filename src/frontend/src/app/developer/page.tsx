import { redirect } from "next/navigation";

// The first developer tool is the landing page until there are more
export default function DeveloperPage() {
  redirect("/developer/widgets");
}
