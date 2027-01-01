import AuthenticatedLayout from "@/components/AuthenticatedLayout";

interface GuestsLayoutProps {
  children: React.ReactNode;
}

export default function GuestsLayout(props: GuestsLayoutProps) {
  return <AuthenticatedLayout>{props.children}</AuthenticatedLayout>;
}
