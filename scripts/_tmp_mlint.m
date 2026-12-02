cd('D:/work/VIVOSkinExpe/PeggySkinBackup/A_code/C_VIVO_skin_project/I_render_stimuli');
msgs = checkcode('compare_phase12.m', '-struct');
if isempty(msgs)
    fprintf('NO_ISSUES\n');
else
    for i = 1:numel(msgs)
        fprintf('L%d C%d %s: %s\n', msgs(i).line, msgs(i).column, msgs(i).id, msgs(i).message);
    end
end
exit(0);
