import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchChannels, fetchChannel, fetchChannelSnapshots, updateChannel, fetchChannelTags } from '@/lib/api';
import type { Channel } from '@/types';

export function useChannels(params?: Parameters<typeof fetchChannels>[0]) {
  return useQuery({
    queryKey: ['channels', params],
    queryFn: () => fetchChannels(params),
  });
}

export function useChannel(id: number) {
  return useQuery({
    queryKey: ['channel', id],
    queryFn: () => fetchChannel(id),
    enabled: !!id,
  });
}

export function useChannelSnapshots(id: number) {
  return useQuery({
    queryKey: ['channel-snapshots', id],
    queryFn: () => fetchChannelSnapshots(id),
    enabled: !!id,
  });
}

export function useChannelTags() {
  return useQuery({
    queryKey: ['channel-tags'],
    queryFn: fetchChannelTags,
  });
}

export function useUpdateChannel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationKey: ['channel-update'],
    // Run updates one at a time: tags are sent as a full list, so order matters
    scope: { id: 'channel-update' },
    mutationFn: ({ id, data }: { id: number; data: Parameters<typeof updateChannel>[1] }) =>
      updateChannel(id, data),
    // Show new tags at once, so adding another before the reply arrives builds on them
    onMutate: async ({ id, data }) => {
      const tags = data.tags;
      if (tags === undefined) return;
      await queryClient.cancelQueries({ queryKey: ['channel', id] });
      queryClient.setQueryData<Channel>(['channel', id], (old) => old && { ...old, tags });
    },
    onSettled: () => {
      // A refetch while more updates are queued would briefly undo them on screen
      if (queryClient.isMutating({ mutationKey: ['channel-update'] }) > 1) return;
      queryClient.invalidateQueries({ queryKey: ['channels'] });
      queryClient.invalidateQueries({ queryKey: ['channel'] });
      queryClient.invalidateQueries({ queryKey: ['channel-tags'] });
    },
  });
}
