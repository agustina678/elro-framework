% Export the Fig. 2 ocean-response grids from Cumulative_Fields_2018.mat to CSV.
% Output (one file per metric): lon, lat, area_km2, baseline, and the response
% (baseline - case, clipped at 0) of the Upstream / Midstream / GBA_Core consumption runs.
%
% NOTE: the case labels (Upstream / Midstream / GBA_Core) are the regional reduction
% experiments; confirm against the run configuration whether each run reduces the
% nutrient-chain (release region) or supply-chain (consumer region) loads.
%
% Set the two paths below. NOT yet run: the dimension order of cumE/cumH is
% detected from size(lon); check the printed sizes on first run.
matfile_path = 'Cumulative_Fields_2018.mat';   % <- edit
out_dir      = 'ocean_response_export';        % <- edit
OCEAN_Q = 2;  HYP_Q = 2;                       % MATLAB 1-based: CEB10, CHD3
CASES   = struct('Upstream',5,'Midstream',6,'GBA_Core',7);   % BASE = 1 (1-based)

if ~exist(out_dir,'dir'), mkdir(out_dir); end
S = load(matfile_path, 'lon','lat','mask','cumE','cumH','area_km2');
sz = size(S.lon);  fprintf('grid %s | cumE %s | cumH %s\n', mat2str(sz), mat2str(size(S.cumE)), mat2str(size(S.cumH)));
sea = S.mask(:) == 1;

export_metric(S.cumE, OCEAN_Q, 'CEB10_eutrophication');
export_metric(S.cumH, HYP_Q,  'CHD3_hypoxia');

function export_metric(C, q, name)
    % C is [grid..., case, threshold] or a permutation; locate dims by size.
    S = evalin('caller','S');  sz = size(S.lon);
    CASES = evalin('caller','CASES'); out_dir = evalin('caller','out_dir'); sea = evalin('caller','sea');
    d = size(C);  ig = find(d == sz(1), 1); 
    gridDims = [find(d == sz(1),1), find(d == sz(2) & (1:numel(d)) ~= find(d==sz(1),1), 1)];
    rest = setdiff(1:numel(d), gridDims);
    C = permute(C, [gridDims rest]);            % -> [x y case threshold] (order of rest kept)
    if size(C,3) < size(C,4), C = permute(C,[1 2 4 3]); end   % ensure dim3 = cases
    base = C(:,:,1,q);
    T = table(S.lon(:), S.lat(:), S.area_km2(:), base(:), 'VariableNames', {'lon','lat','area_km2','baseline'});
    f = fieldnames(CASES);
    for k = 1:numel(f)
        r = base - C(:,:,CASES.(f{k}),q);  r(r<0) = 0;
        T.(['response_' f{k}]) = r(:);
    end
    T = T(sea,:);
    writetable(T, fullfile(out_dir, ['fig2_ocean_response_' name '.csv']));
    fprintf('%s: %d sea cells written\n', name, height(T));
end
