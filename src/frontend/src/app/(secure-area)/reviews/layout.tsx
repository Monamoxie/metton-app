import AuthenticatedLayout from "@/components/AuthenticatedLayout";

interface ReviewsLayoutProps {
  children: React.ReactNode;
}

export default function ReviewsLayout(props: ReviewsLayoutProps) {
  return <AuthenticatedLayout>{props.children}</AuthenticatedLayout>;
}
