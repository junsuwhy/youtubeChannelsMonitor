import { useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TagPicker } from './TagPicker';

vi.mock('@/hooks/useChannels', () => ({
  useChannelTags: () => ({ data: ['COVID', '假政治', '政治', '健康謠言'] }),
}));

beforeAll(() => {
  // cmdk needs these; jsdom has neither
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as any;
  Element.prototype.scrollIntoView ??= () => {};
});

const setup = (initial: string[] = []) => {
  const onChange = vi.fn();
  const onDraftChange = vi.fn();
  const Wrapper = () => {
    const [tags, setTags] = useState(initial);
    return (
      <TagPicker selected={tags} onDraftChange={onDraftChange} onChange={(t) => { onChange(t); setTags(t); }} />
    );
  };
  render(<Wrapper />);
  return { onChange, onDraftChange, input: screen.getByTestId('tag-picker-input'), user: userEvent.setup() };
};

const options = () => screen.queryAllByRole('option').map((o) => o.textContent);

describe('TagPicker', () => {
  it('聚焦時列出已有且尚未加上的 hashtag', async () => {
    const { input, user } = setup(['政治']);
    await user.click(input);
    expect(options()).toEqual(['#COVID', '#假政治', '#健康謠言']);
  });

  it('隨打即找，開頭相符的排前面，Enter 填入第一個', async () => {
    const { input, user, onChange } = setup();
    await user.type(input, '#政');
    expect(options()).toEqual(['#政治', '#假政治', '新增「#政」']);
    await user.keyboard('{Enter}');
    expect(onChange).toHaveBeenCalledWith(['政治']);
    expect(input).toHaveValue('');
  });

  it('點選建議可填入', async () => {
    const { input, user, onChange } = setup(['政治']);
    await user.type(input, '謠言');
    await user.click(screen.getByText('#健康謠言'));
    expect(onChange).toHaveBeenCalledWith(['政治', '健康謠言']);
  });

  it('沒有相符時可新增', async () => {
    const { input, user, onChange } = setup();
    await user.type(input, '詐騙{Enter}');
    expect(onChange).toHaveBeenCalledWith(['詐騙']);
  });

  it('不分大小寫沿用已有寫法，已加上的不重複', async () => {
    const { input, user, onChange } = setup();
    await user.type(input, 'covid{Enter}');
    expect(onChange).toHaveBeenLastCalledWith(['COVID']);
    await user.type(input, 'covid{Enter}');
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it('逗號分隔可一次加入多個', async () => {
    const { input, onChange } = setup();
    fireEvent.change(input, { target: { value: '#政治，新聞, 詐' } });
    expect(onChange).toHaveBeenCalledWith(['政治', '新聞']);
    expect(input).toHaveValue('詐');
  });

  it('輸入法組字中按 Enter 不會送出', async () => {
    const { input, user, onChange } = setup();
    await user.type(input, '政');
    fireEvent.keyDown(input, { key: 'Enter', keyCode: 229 });
    expect(onChange).not.toHaveBeenCalled();
  });

  it('回報尚未加入的文字，加入後清空', async () => {
    const { input, user, onDraftChange } = setup();
    await user.type(input, '詐騙');
    expect(onDraftChange).toHaveBeenLastCalledWith('詐騙');
    await user.keyboard('{Enter}');
    expect(onDraftChange).toHaveBeenLastCalledWith('');
  });
});
