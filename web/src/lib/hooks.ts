import { useMutation, useQueryClient, type QueryKey } from "@tanstack/react-query";
import { useToast } from "../components/ui";

/**
 * Мутація з типовою поведінкою: після успіху показує повідомлення
 * й оновлює вказані запити, а помилку показує тостом.
 */
export function useAction<TVars = void, TResult = unknown>(
  fn: (vars: TVars) => Promise<TResult>,
  options: {
    success?: string | ((result: TResult) => string | undefined);
    invalidate?: QueryKey[];
    onSuccess?: (result: TResult, vars: TVars) => void;
  } = {},
) {
  const queryClient = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: fn,
    onSuccess: (result, vars) => {
      for (const key of options.invalidate ?? []) queryClient.invalidateQueries({ queryKey: key });
      const message = typeof options.success === "function" ? options.success(result) : options.success;
      if (message) toast.ok(message);
      options.onSuccess?.(result, vars);
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "Помилка"),
  });
}
