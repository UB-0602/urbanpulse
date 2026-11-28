/**
 * Custom hook for fetching and caching city data.
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchCityData, fetchStats, triggerIngest, type CityData, type StatsData } from '@/api/client';

export function useCityData() {
  return useQuery<CityData>({
    queryKey: ['cityData'],
    queryFn: () => fetchCityData(),
    staleTime: 5 * 60 * 1000,
    retry: 2,
  });
}

export function useStats() {
  return useQuery<StatsData>({
    queryKey: ['stats'],
    queryFn: fetchStats,
    staleTime: 30 * 1000,
  });
}

export function useIngest() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (force: boolean) => triggerIngest(force),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cityData'] });
      queryClient.invalidateQueries({ queryKey: ['stats'] });
    },
  });
}
