import { Navigate, Outlet, useLocation } from "react-router-dom";
import Spinner from "@/shared/ui/Spinner";
import { useAuth, type Perfil } from "./auth";

export default function RotaProtegida({ perfis }: { perfis?: Perfil[] }) {
  const { usuario, carregando } = useAuth();
  const local = useLocation();
  if (carregando) return <Spinner />;
  if (!usuario) return <Navigate to="/login" replace state={{ de: local.pathname + local.search }} />;
  if (perfis && !perfis.includes(usuario.perfil)) return <p className="erro">Seu perfil não tem acesso a esta página.</p>;
  return <Outlet />;
}
