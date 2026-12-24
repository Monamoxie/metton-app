import AuthenticatedLayout from "@/components/AuthenticatedLayout";

interface SearchLayoutProps {
  children: React.ReactNode;
}

export default function SearchLayout(props: SearchLayoutProps) {
  return <AuthenticatedLayout>{props.children}</AuthenticatedLayout>;
}
