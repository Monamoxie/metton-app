import AuthenticatedLayout from "@/components/AuthenticatedLayout";

interface EventTypesLayoutProps {
  children: React.ReactNode;
}

export default function EventTypesLayout(props: EventTypesLayoutProps) {
  return <AuthenticatedLayout>{props.children}</AuthenticatedLayout>;
}
