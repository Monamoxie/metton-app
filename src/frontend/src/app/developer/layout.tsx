import AuthenticatedLayout from "@/components/AuthenticatedLayout";

export default function DeveloperLayout({ children }: { children: React.ReactNode }) {
  return <AuthenticatedLayout>{children}</AuthenticatedLayout>;
}
