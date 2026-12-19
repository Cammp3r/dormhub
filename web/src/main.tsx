import { StrictMode, Suspense, lazy, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useSearchParams } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "./index.css";
import { AuthProvider, useAuth } from "./lib/auth";
import { ApiError } from "./lib/api";
import { APP_NAME } from "./lib/format";
import { Empty, LinkButton, Loading, ToastProvider } from "./components/ui";
import { AppLayout, PublicLayout, RequireAuth, ServicesPage, StaffLayout } from "./components/layouts";
import Landing from "./pages/public/Landing";
import Catalog from "./pages/public/Catalog";
import PropertyPage from "./pages/public/PropertyPage";
import { ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage } from "./pages/public/Auth";
import Home from "./pages/app/Home";
import Announcements from "./pages/app/Announcements";
import Chat from "./pages/app/Chat";
import Maintenance from "./pages/app/Maintenance";
import Parcels from "./pages/app/Parcels";
import Bookings from "./pages/app/Bookings";
import Guests from "./pages/app/Guests";
import Community from "./pages/app/Community";
import Safety from "./pages/app/Safety";
import Tenancy from "./pages/app/Tenancy";
import Applications, { ApplyPage, ContractPage, JoinPage } from "./pages/app/Applications";
import { NotificationsPage, ProfilePage } from "./pages/app/Profile";
// Панель персоналу вантажиться окремим шматком: мешканцям вона не потрібна.
const StaffDashboard = lazy(() => import("./pages/staff/Dashboard"));
const housing = () => import("./pages/staff/Housing");
const ops = () => import("./pages/staff/Operations");
const manage = () => import("./pages/staff/Manage");
const StaffApplications = lazy(() => housing().then((m) => ({ default: m.StaffApplications })));
const StaffResidents = lazy(() => housing().then((m) => ({ default: m.StaffResidents })));
const StaffRooms = lazy(() => housing().then((m) => ({ default: m.StaffRooms })));
const StaffMaintenance = lazy(() => ops().then((m) => ({ default: m.StaffMaintenance })));
const StaffParcels = lazy(() => ops().then((m) => ({ default: m.StaffParcels })));
const StaffGuests = lazy(() => ops().then((m) => ({ default: m.StaffGuests })));
const StaffFacilities = lazy(() => ops().then((m) => ({ default: m.StaffFacilities })));
const StaffAnnouncements = lazy(() => manage().then((m) => ({ default: m.StaffAnnouncements })));
const StaffEvents = lazy(() => manage().then((m) => ({ default: m.StaffEvents })));
const StaffModeration = lazy(() => manage().then((m) => ({ default: m.StaffModeration })));
const StaffSafety = lazy(() => manage().then((m) => ({ default: m.StaffSafety })));
const StaffSettings = lazy(() => manage().then((m) => ({ default: m.StaffSettings })));
const StaffAdmin = lazy(() => manage().then((m) => ({ default: m.StaffAdmin })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: true,
      retry: (count, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 2,
    },
  },
});

/** Сторінки, доступні лише мешканцям: інших ведемо на головну. */
function ResidentOnly({ children }: { children: React.ReactNode }) {
  const { me } = useAuth();
  if (!me?.residency) return <Navigate to="/home" replace />;
  return <>{children}</>;
}

function StaffChat() {
  const { staffProperty } = useAuth();
  const [params] = useSearchParams();
  return <Chat propertyId={Number(params.get("property")) || staffProperty?.property_id} />;
}

function ChatRoute() {
  const { me } = useAuth();
  if (me?.residency) return <Chat />;
  if (me?.staff_properties.length) return <StaffChat />;
  return <Navigate to="/home" replace />;
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}

function TitleSync() {
  useEffect(() => {
    document.title = APP_NAME;
  }, []);
  return null;
}

function NotFound() {
  return <Empty title="Сторінку не знайдено" action={<LinkButton to="/">На головну</LinkButton>}>Можливо, посилання застаріло.</Empty>;
}

function AppRoutes() {
  const { loading } = useAuth();
  if (loading) return <Loading />;
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<Landing />} />
        <Route path="catalog" element={<Catalog />} />
        <Route path="catalog/:id" element={<PropertyPage />} />
      </Route>
      <Route path="login" element={<LoginPage />} />
      <Route path="register" element={<RegisterPage />} />
      <Route path="forgot-password" element={<ForgotPasswordPage />} />
      <Route path="reset-password" element={<ResetPasswordPage />} />

      <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
        <Route path="home" element={<Home />} />
        <Route path="services" element={<ServicesPage />} />
        <Route path="announcements" element={<ResidentOnly><Announcements /></ResidentOnly>} />
        <Route path="chat" element={<ChatRoute />} />
        <Route path="chat/:channelId" element={<ChatRoute />} />
        <Route path="maintenance" element={<ResidentOnly><Maintenance /></ResidentOnly>} />
        <Route path="parcels" element={<ResidentOnly><Parcels /></ResidentOnly>} />
        <Route path="bookings" element={<ResidentOnly><Bookings /></ResidentOnly>} />
        <Route path="guests" element={<ResidentOnly><Guests /></ResidentOnly>} />
        <Route path="community" element={<ResidentOnly><Community /></ResidentOnly>} />
        <Route path="safety" element={<ResidentOnly><Safety /></ResidentOnly>} />
        <Route path="tenancy" element={<ResidentOnly><Tenancy /></ResidentOnly>} />
        <Route path="applications" element={<Applications />} />
        <Route path="apply/:propertyId" element={<ApplyPage />} />
        <Route path="contracts/:id" element={<ContractPage />} />
        <Route path="join" element={<JoinPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="notifications" element={<NotificationsPage />} />
      </Route>

      <Route path="staff" element={<RequireAuth><StaffLayout /></RequireAuth>}>
        <Route index element={<StaffDashboard />} />
        <Route path="applications" element={<StaffApplications />} />
        <Route path="residents" element={<StaffResidents />} />
        <Route path="rooms" element={<StaffRooms />} />
        <Route path="announcements" element={<StaffAnnouncements />} />
        <Route path="maintenance" element={<StaffMaintenance />} />
        <Route path="parcels" element={<StaffParcels />} />
        <Route path="guests" element={<StaffGuests />} />
        <Route path="facilities" element={<StaffFacilities />} />
        <Route path="events" element={<StaffEvents />} />
        <Route path="moderation" element={<StaffModeration />} />
        <Route path="safety" element={<StaffSafety />} />
        <Route path="settings" element={<StaffSettings />} />
        <Route path="admin" element={<StaffAdmin />} />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <ScrollToTop />
            <TitleSync />
            <Suspense fallback={<Loading />}>
              <AppRoutes />
            </Suspense>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
);
