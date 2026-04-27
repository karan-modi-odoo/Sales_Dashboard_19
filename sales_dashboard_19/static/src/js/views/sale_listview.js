import { registry } from "@web/core/registry";
import { SaleDashBoard } from "@adx_sales_dashboard/js/views/sale_dashboard";
import { SaleFileUploadListRenderer } from '@sale/views/sale_file_upload_list/sale_file_upload_list_renderer';
import { saleFileUploadListView } from '@sale/views/sale_file_upload_list/sale_file_upload_list_view';

export class SaleDashBoardRenderer extends SaleFileUploadListRenderer {
    static template = "adx_sales_dashboard.ListRenderer";
    static components = Object.assign({}, SaleFileUploadListRenderer.components, { SaleDashBoard });
}

export const SaleDashBoardListView = {
    ...saleFileUploadListView,
    Renderer: SaleDashBoardRenderer,
};

registry.category("views").add("sale_dashboard_list", SaleDashBoardListView);
