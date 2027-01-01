import GuestProfile from "@/components/guests/GuestProfile";

export default async function Page({ params }: { params: Promise<{ guestId: string }> }) {
  const { guestId } = await params;
  return <GuestProfile guestId={guestId} />;
}
