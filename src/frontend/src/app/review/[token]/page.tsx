import ReviewFormPage from "@/components/reviews/ReviewFormPage";

export default async function Page({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <ReviewFormPage token={token} />;
}
