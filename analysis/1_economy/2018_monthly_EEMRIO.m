clear; clc;

%% =========================================================
% EEMRIO Operator
% Environmentally Extended Multi-Regional Input-Output Model
%
% Input : MRIO matrices and nutrient discharge inventories
% Output: Producer city-sector to final-demand city-sector
%% =========================================================

%% ---------- Paths ----------
base_dir = pwd;

mrio_dir = fullfile(base_dir,'data','mrio');
inv_dir  = fullfile(base_dir,'data','inventory');
out_dir  = fullfile(base_dir,'output','eemrio');

if ~exist(out_dir,'dir'), mkdir(out_dir); end

mrio_file = fullfile(mrio_dir,'MRIO.mat');

%% ---------- Configuration ----------
species = {'orgn','nh3n','no3n','sedp','solp'};

n_cities = 313;
n_sector = 42;
n_fd     = 5;
n_node   = n_cities*n_sector;
n_months = 12;

%% ---------- MRIO ----------
load(mrio_file,'MRIO');

Z = MRIO.Z;
F = MRIO.F;
X = MRIO.X(:);

%% ---------- Final demand by consumer city ----------
Fsum = zeros(n_node,n_cities);

for j = 1:n_cities
    cols = (j-1)*n_fd + (1:n_fd);
    Fsum(:,j) = sum(F(:,cols),2);
end

%% ---------- Sector-resolved final demand ----------
% Rows: producer city-sector
% Cols: final-demand city-sector

Y = sparse(n_node,n_node);

for i = 1:n_cities

    rows = (i-1)*n_sector + (1:n_sector);

    for j = 1:n_cities

        cols = (j-1)*n_sector + (1:n_sector);
        Y(rows,cols) = spdiags(Fsum(rows,j),0,n_sector,n_sector);

    end
end

%% ---------- Technical coefficients and Leontief inverse ----------
A = Z ./ X';
A(~isfinite(A)) = 0;

L = (eye(n_node)-A) \ eye(n_node);

%% ---------- Supply-chain attribution matrix ----------
B = L*Y;

%% =========================================================
% Nutrient discharge attribution
%% =========================================================

for sp_i = 1:numel(species)

    sp = species{sp_i};

    inventory_file = fullfile(inv_dir, ...
        sprintf('inventory_%s.xlsx',sp));

    for mon = 1:n_months

        %% ---------- Nutrient discharge inventory ----------
        % Rows: sectors
        % Cols: cities

        Inventory = readmatrix(inventory_file, ...
            'Sheet',num2str(mon), ...
            'Range','C6:LC47');

        E = reshape(Inventory,[n_node,1]);

        %% ---------- Environmental intensity ----------
        e = E ./ X;
        e(~isfinite(e)) = 0;

        %% ---------- EEMRIO attribution ----------
        % Rows: physical discharge locations
        % Cols: final-demand locations

        D = spdiags(e,0,n_node,n_node)*B;

        %% ---------- Accounting check ----------
        fprintf('%s | Month %02d | Inventory: %.6g | EEMRIO: %.6g\n', ...
            sp,mon,sum(E),sum(D,'all'));

        %% ---------- Output ----------
        output_file = fullfile(out_dir, ...
            sprintf('%s_m%02d.mat',sp,mon));

        save(output_file,'D','-v7.3');

    end
end