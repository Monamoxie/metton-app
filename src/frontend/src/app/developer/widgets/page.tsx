import { Container, Typography } from "@mui/material";
import DeveloperTabs from "@/components/developer/DeveloperTabs";
import WidgetKeysPage from "@/components/developer/widgets/WidgetKeysPage";

export default function DeveloperWidgetsPage() {
  return (
    <Container sx={{ mt: 10, mb: 6 }}>
      <Typography variant="h5" component="h1" sx={{ mb: 2 }}>
        Developer
      </Typography>
      <DeveloperTabs />
      <WidgetKeysPage />
    </Container>
  );
}
