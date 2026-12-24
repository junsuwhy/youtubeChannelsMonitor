import { useState } from "react";
import { Hash, Plus } from "lucide-react";
import { Command as CommandPrimitive } from "cmdk";
import { Command, CommandGroup, CommandItem, CommandList } from "@/components/ui/command";
import { useChannelTags } from "@/hooks/useChannels";
import { cleanTag, findTag, matchTags, mergeTags } from "@/lib/tags";
import { cn } from "@/lib/utils";

interface TagPickerProps {
  /** Tags already applied; they are left out of the suggestions. */
  selected: string[];
  /** Receives the complete new tag list, only when something was added. */
  onChange: (tags: string[]) => void;
  /** Reports typed text not added yet, so a form can include it on submit. */
  onDraftChange?: (draft: string) => void;
  /** Keep the list in the layout at a fixed height, so it never covers what is below. */
  inline?: boolean;
  autoFocus?: boolean;
  placeholder?: string;
  className?: string;
  "data-testid"?: string;
}

/**
 * Hashtag input that searches existing tags as you type.
 * Enter/click takes the highlighted row; a comma adds the typed text as is.
 */
export function TagPicker({
  selected,
  onChange,
  onDraftChange,
  inline = false,
  autoFocus,
  placeholder = "輸入 hashtag，可選擇已有的或新增...",
  className,
  "data-testid": testId = "tag-picker-input",
}: TagPickerProps) {
  const { data: existing = [] } = useChannelTags();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const typed = cleanTag(query);
  const suggestions = matchTags(existing, selected, query);
  const alreadySelected = !!typed && !!findTag(selected, typed);
  const canCreate = !!typed && !alreadySelected && !findTag(existing, typed);
  const showList = inline || (open && (suggestions.length > 0 || canCreate || alreadySelected));

  const add = (tags: string[]) => {
    const next = mergeTags(selected, tags, existing);
    if (next.length > selected.length) onChange(next);
  };

  const updateQuery = (value: string) => {
    setQuery(value);
    onDraftChange?.(value);
  };

  const pick = (tag: string) => {
    add([tag]);
    updateQuery("");
  };

  const handleQueryChange = (value: string) => {
    setOpen(true);
    const parts = value.split(/[,，]/);
    const rest = parts.pop() ?? "";
    if (parts.length > 0) add(parts);
    updateQuery(rest.trimStart());
  };

  return (
    <Command
      shouldFilter={false}
      label="Hashtag"
      className={cn("relative h-auto overflow-visible bg-transparent", className)}
    >
      <div className="flex h-9 items-center rounded-md border border-input bg-background px-3 focus-within:ring-2 focus-within:ring-ring">
        <Hash className="mr-1.5 h-4 w-4 shrink-0 opacity-50" />
        <CommandPrimitive.Input
          value={query}
          onValueChange={handleQueryChange}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={(e) => {
            if (e.key === "Escape") setOpen(false);
          }}
          autoFocus={autoFocus}
          placeholder={placeholder}
          className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground"
          data-testid={testId}
        />
      </div>
      {showList && (
        <CommandList
          // Keep focus in the input so a click on a row is not swallowed by blur
          onMouseDown={(e) => e.preventDefault()}
          className={cn(
            "mt-1 rounded-md border bg-popover",
            inline ? "h-[180px]" : "absolute left-0 right-0 top-full z-50 max-h-[220px] shadow-md"
          )}
          data-testid="tag-picker-list"
        >
          <CommandGroup>
            {suggestions.map((tag) => (
              <CommandItem key={tag} value={`tag:${tag}`} onSelect={() => pick(tag)}>
                #{tag}
              </CommandItem>
            ))}
            {canCreate && (
              <CommandItem value={`create:${typed}`} onSelect={() => pick(typed)}>
                <Plus />
                新增「#{typed}」
              </CommandItem>
            )}
          </CommandGroup>
          {alreadySelected && suggestions.length === 0 && (
            <div className="px-3 py-2 text-sm text-muted-foreground">已加上 #{typed}</div>
          )}
        </CommandList>
      )}
    </Command>
  );
}
