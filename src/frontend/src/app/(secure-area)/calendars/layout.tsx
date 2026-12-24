import AuthenticatedLayout from "@/components/AuthenticatedLayout";

interface CalendarsLayoutProps {
  children: React.ReactNode;
}

export default function CalendarsLayout(props: CalendarsLayoutProps) {
  return <AuthenticatedLayout>{props.children}</AuthenticatedLayout>;
}
