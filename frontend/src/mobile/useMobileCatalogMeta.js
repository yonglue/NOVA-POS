import { computed, toValue } from "vue";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { apiFetch } from "../utils/api";
import { isMobileOnline } from "./offline";

export const MOBILE_CATEGORIES_QUERY_KEY = ["mobile", "categories"];
export const MOBILE_UNITS_QUERY_KEY = ["mobile", "units"];

async function fetchJsonList(url) {
  const res = await apiFetch(url, { silent: true });
  if (!res.ok) throw new Error(`Failed to fetch ${url}: ${res.status}`);
  const data = await res.json().catch(() => []);
  return Array.isArray(data) ? data : [];
}

/**
 * 移动端共享分类与单位查询（基于 vue-query 缓存，避免多个弹窗打开时重复请求）。
 */
export function useMobileCatalogMeta(enabledSource = true) {
  const queryClient = useQueryClient();
  const isEnabled = computed(() => Boolean(toValue(enabledSource)) && isMobileOnline.value);

  const categoriesQuery = useQuery({
    queryKey: MOBILE_CATEGORIES_QUERY_KEY,
    queryFn: () => fetchJsonList("/api/categories"),
    enabled: isEnabled,
    staleTime: 60 * 1000,
  });

  const unitsQuery = useQuery({
    queryKey: MOBILE_UNITS_QUERY_KEY,
    queryFn: () => fetchJsonList("/api/units"),
    enabled: isEnabled,
    staleTime: 60 * 1000,
  });

  const categories = computed(() => categoriesQuery.data.value || []);
  const categoryNames = computed(() =>
    categories.value
      .map((item) => (typeof item === "string" ? item : item?.name))
      .filter(Boolean),
  );

  const units = computed(() => unitsQuery.data.value || []);
  const unitNames = computed(() =>
    units.value
      .map((item) => (typeof item === "string" ? item : item?.name))
      .filter(Boolean),
  );

  function invalidateCategories() {
    return queryClient.invalidateQueries({ queryKey: MOBILE_CATEGORIES_QUERY_KEY });
  }

  function invalidateUnits() {
    return queryClient.invalidateQueries({ queryKey: MOBILE_UNITS_QUERY_KEY });
  }

  return {
    categories,
    categoryNames,
    units,
    unitNames,
    categoriesQuery,
    unitsQuery,
    invalidateCategories,
    invalidateUnits,
  };
}
