import { Navigate, Outlet, useLocation } from "react-router-dom";
import Spinner from "@/shared/ui/Spinner";
import { useAuth, type Perfil } from "./auth";

/** Aceita apenas caminhos internos ("/..." e não "//...") — nunca URLs externas. */
function destinoInterno(destino: string): string {
  return destino.startsWith("/") && !destino.startsWith("//") ? destino : "/login";
}

type Props = { perfis?: Perfil[]; destino?: string };

export default function RotaProtegida({ perfis, destino = "/login" }: Props) {
  const { usuario, carregando } = useAuth();
  const local = useLocation();
  if (carregando) return <Spinner />;
  if (!usuario) return <Navigate to={destinoInterno(destino)} replace state={{ de: local.pathname + local.search }} />;
  if (perfis && !perfis.includes(usuario.perfil)) return <p className="erro">Seu perfil não tem acesso a esta página.</p>;
  return <Outlet />;
}
